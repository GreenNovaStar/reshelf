"""Carry out a plan, journaling each step before it happens."""

import errno
import os
import shutil
from dataclasses import dataclass
from pathlib import Path

from reshelf.journal import MODES, Journal, Mode
from reshelf.planner import Plan

PARTIAL_SUFFIX = ".reshelf-partial"
# Windows reports cross-drive hardlinks/renames as ERROR_NOT_SAME_DEVICE.
_WIN_NOT_SAME_DEVICE = 17


class PlanHasConflictsError(ValueError):
    pass


@dataclass(frozen=True)
class ApplyResult:
    run_id: int
    done: int
    # Set when an operation failed; the run stops at the first failure.
    error: str | None = None

    @property
    def ok(self) -> bool:
        return self.error is None


def apply_plan(plan: Plan, journal: Journal, mode: Mode = "link") -> ApplyResult:
    if mode not in MODES:
        raise ValueError(f"Unknown mode '{mode}'. Choose one of: {', '.join(MODES)}.")
    if not plan.ok:
        raise PlanHasConflictsError(
            f"The plan has {len(plan.conflicts)} conflict(s); resolve them before applying."
        )

    run_id = journal.start_run(
        mode=mode,
        source_root=plan.source_root,
        dest_root=plan.dest_root,
        preset=plan.preset,
        pattern=plan.pattern,
    )
    done = 0
    for seq, op in enumerate(plan.operations):
        op_id = journal.add_operation(run_id, seq, op.source, op.target)
        try:
            _make_parents(journal, run_id, op.target.parent)
            # Something may have appeared since the plan was made.
            if os.path.lexists(op.target):
                raise FileExistsError(errno.EEXIST, "Target already exists", str(op.target))
            _perform(mode, op.source, op.target)
            stat = op.target.stat()
        except OSError as exc:
            message = describe_error(exc, mode)
            journal.set_operation_state(op_id, "failed", error=message)
            journal.set_run_status(run_id, "failed")
            return ApplyResult(run_id, done, message)
        journal.set_operation_state(op_id, "done", size=stat.st_size, mtime_ns=stat.st_mtime_ns)
        done += 1

    journal.set_run_status(run_id, "applied")
    return ApplyResult(run_id, done)


def describe_error(exc: OSError, mode: Mode) -> str:
    message = f"{exc.strerror or exc}: {exc.filename or ''}".rstrip(": ")
    cross_device = exc.errno == errno.EXDEV or getattr(exc, "winerror", None) == (
        _WIN_NOT_SAME_DEVICE
    )
    if mode == "link" and cross_device:
        message += " (hardlinks only work within one drive; use --mode copy)"
    return message


def _make_parents(journal: Journal, run_id: int, folder: Path) -> None:
    missing: list[Path] = []
    current = folder
    while not current.exists():
        missing.append(current)
        current = current.parent
    for path in reversed(missing):
        # Recorded first so a crash right after mkdir still lets undo clean it up.
        journal.add_created_dir(run_id, path)
        path.mkdir(exist_ok=True)


def _perform(mode: Mode, source: Path, target: Path) -> None:
    if mode == "link":
        os.link(source, target)
    elif mode == "copy":
        # Copy under a temporary name so an interrupted copy never looks complete.
        partial = target.with_name(target.name + PARTIAL_SUFFIX)
        try:
            shutil.copy2(source, partial)
            os.rename(partial, target)
        except OSError:
            partial.unlink(missing_ok=True)
            raise
    else:
        move(source, target)


def move(source: Path, target: Path) -> None:
    """Rename, falling back to copy-and-delete when crossing drives."""
    try:
        os.rename(source, target)
    except OSError as exc:
        if exc.errno != errno.EXDEV and getattr(exc, "winerror", None) != _WIN_NOT_SAME_DEVICE:
            raise
        shutil.move(source, target)
