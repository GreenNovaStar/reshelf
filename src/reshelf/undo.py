"""Reverse a journaled run.

Undo never deletes a file it can't prove it made: anything replaced, edited, or
left as the only remaining copy is kept and reported instead.
"""

import os
from dataclasses import dataclass, field
from pathlib import Path

from reshelf.apply import PARTIAL_SUFFIX, move
from reshelf.journal import Journal, OperationRecord, Run

_UNDOABLE_RUNS = ("applying", "applied", "failed", "partially_undone")
_UNDOABLE_OPS = ("pending", "done", "undo_failed")


class UndoError(Exception):
    pass


@dataclass
class UndoResult:
    run_id: int
    undone: int = 0
    problems: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.problems


class _Keep(Exception):
    """This operation can't be safely reversed; the message says why."""


def find_run(journal: Journal, run_id: int | None) -> Run:
    if run_id is None:
        for run in journal.runs():
            if run.status in _UNDOABLE_RUNS:
                return run
        raise UndoError("There are no runs to undo.")
    run = journal.get_run(run_id)
    if run is None:
        raise UndoError(f"Run {run_id} doesn't exist.")
    if run.status not in _UNDOABLE_RUNS:
        raise UndoError(f"Run {run_id} is already {run.status.replace('_', ' ')}.")
    return run


def undo_run(journal: Journal, run_id: int | None = None) -> UndoResult:
    run = find_run(journal, run_id)
    result = UndoResult(run.id)

    for op in reversed(journal.operations(run.id)):
        if op.state not in _UNDOABLE_OPS:
            continue
        try:
            if run.mode == "rename":
                _undo_rename(op)
            else:
                _undo_created_file(op, run.mode)
        except _Keep as keep:
            message = f"{op.target}: {keep}"
            result.problems.append(message)
            journal.set_operation_state(op.id, "undo_failed", error=str(keep))
            continue
        except OSError as exc:
            message = f"{op.target}: {exc.strerror or exc}"
            result.problems.append(message)
            journal.set_operation_state(op.id, "undo_failed", error=str(exc))
            continue
        journal.set_operation_state(op.id, "undone")
        result.undone += 1

    for folder in reversed(journal.created_dirs(run.id)):
        _remove_if_empty(folder)

    journal.set_run_status(run.id, "undone" if result.ok else "partially_undone")
    return result


def _undo_created_file(op: OperationRecord, mode: str) -> None:
    """link/copy runs created op.target; remove it if it's still what we made."""
    if mode == "copy":
        Path(str(op.target) + PARTIAL_SUFFIX).unlink(missing_ok=True)
    if not os.path.lexists(op.target):
        return  # never created, or already removed

    if not op.source.exists():
        raise _Keep("the original is gone, so this is the only copy; kept it")

    if mode == "link":
        if not _same_file(op.source, op.target):
            raise _Keep("it was replaced after the run; kept it")
    elif op.state == "done":
        stat = op.target.stat()
        if (stat.st_size, stat.st_mtime_ns) != (op.size, op.mtime_ns):
            raise _Keep("it was modified after the run; kept it")
    else:
        # Interrupted before it was fingerprinted. The copy only gets its final
        # name once complete, so a matching size and mtime means it's ours.
        src, dst = op.source.stat(), op.target.stat()
        if (src.st_size, src.st_mtime_ns) != (dst.st_size, dst.st_mtime_ns):
            raise _Keep("can't confirm reshelf made it; kept it")
    op.target.unlink()


def _undo_rename(op: OperationRecord) -> None:
    """rename runs moved op.source to op.target; move it back."""
    target_exists = os.path.lexists(op.target)
    source_exists = os.path.lexists(op.source)
    if op.state == "pending" and source_exists and not target_exists:
        return  # interrupted before the move happened
    if not target_exists:
        raise _Keep("the renamed file is missing; nothing to move back")
    if source_exists:
        raise _Keep(f"something now exists at the original path {op.source}; left both")
    # Moving back never loses data, so edits made since the run don't block it.
    op.source.parent.mkdir(parents=True, exist_ok=True)
    move(op.target, op.source)


def _same_file(a: Path, b: Path) -> bool:
    try:
        return a.samefile(b)
    except OSError:
        return False


def _remove_if_empty(folder: Path) -> None:
    try:
        folder.rmdir()
    except OSError:
        pass  # not empty (holds other files) or already gone
