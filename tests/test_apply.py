import errno
import os
from pathlib import Path

import pytest

from reshelf import apply as apply_module
from reshelf.apply import PARTIAL_SUFFIX, PlanHasConflictsError, apply_plan, describe_error
from reshelf.journal import Journal
from reshelf.patterns import compile_pattern
from reshelf.planner import Plan, build_plan
from reshelf.presets import get_preset

PATTERN = compile_pattern("{show}.S{season}E{episode}*")


def make_files(root: Path, *names: str) -> None:
    for name in names:
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(name, encoding="utf-8")


def plan_for(tmp_path: Path, *names: str) -> Plan:
    make_files(tmp_path / "src", *names)
    return build_plan(tmp_path / "src", tmp_path / "lib", PATTERN, get_preset("plex"))


@pytest.fixture
def journal(tmp_path: Path):
    with Journal(tmp_path / "journal.db") as db:
        yield db


def test_link_mode_leaves_originals_and_journals_everything(
    tmp_path: Path, journal: Journal
) -> None:
    plan = plan_for(tmp_path, "Lost.S01E01.mkv", "Lost.S01E01.en.srt")
    result = apply_plan(plan, journal)

    assert result.ok and result.done == 2
    source = tmp_path / "src" / "Lost.S01E01.mkv"
    target = tmp_path / "lib" / "Lost" / "Season 01" / "Lost - s01e01.mkv"
    assert source.exists() and target.samefile(source)
    assert (tmp_path / "lib" / "Lost" / "Season 01" / "Lost - s01e01.en.srt").exists()

    run = journal.get_run(result.run_id)
    assert run is not None
    assert (run.status, run.mode, run.preset, run.pattern) == (
        "applied",
        "link",
        "plex",
        "{show}.S{season}E{episode}*",
    )
    ops = journal.operations(result.run_id)
    assert [op.state for op in ops] == ["done", "done"]
    assert ops[0].size == target.stat().st_size
    assert ops[0].mtime_ns == target.stat().st_mtime_ns


def test_copy_mode_makes_independent_copies(tmp_path: Path, journal: Journal) -> None:
    plan = plan_for(tmp_path, "Lost.S01E01.mkv")
    assert apply_plan(plan, journal, "copy").ok
    source = tmp_path / "src" / "Lost.S01E01.mkv"
    target = plan.operations[0].target
    assert target.read_text(encoding="utf-8") == source.read_text(encoding="utf-8")
    assert not target.samefile(source)
    assert not list(tmp_path.rglob(f"*{PARTIAL_SUFFIX}"))


def test_rename_mode_moves_originals(tmp_path: Path, journal: Journal) -> None:
    plan = plan_for(tmp_path, "Lost.S01E01.mkv")
    assert apply_plan(plan, journal, "rename").ok
    assert not (tmp_path / "src" / "Lost.S01E01.mkv").exists()
    assert plan.operations[0].target.read_text(encoding="utf-8") == "Lost.S01E01.mkv"


def test_plan_with_conflicts_is_refused(tmp_path: Path, journal: Journal) -> None:
    plan = plan_for(tmp_path, "a/Lost.S01E01.mkv", "b/Lost.S01E01.mkv")
    with pytest.raises(PlanHasConflictsError):
        apply_plan(plan, journal)
    assert journal.runs() == []
    assert not (tmp_path / "lib").exists()


def test_unknown_mode_is_refused(tmp_path: Path, journal: Journal) -> None:
    with pytest.raises(ValueError, match="Unknown mode"):
        apply_plan(plan_for(tmp_path, "Lost.S01E01.mkv"), journal, "teleport")  # type: ignore[arg-type]


def test_operation_is_journaled_as_pending_before_it_happens(
    tmp_path: Path, journal: Journal, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen: list[str] = []
    real_perform = apply_module._perform

    def spy(mode, source, target):
        run_id = journal.runs()[0].id
        seen.append(journal.operations(run_id)[-1].state)
        real_perform(mode, source, target)

    monkeypatch.setattr(apply_module, "_perform", spy)
    apply_plan(plan_for(tmp_path, "Lost.S01E01.mkv"), journal)
    assert seen == ["pending"]


def test_failure_stops_run_and_is_recorded(
    tmp_path: Path, journal: Journal, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls = 0
    real_perform = apply_module._perform

    def flaky(mode, source, target):
        nonlocal calls
        calls += 1
        if calls == 2:
            raise PermissionError(errno.EACCES, "Access is denied", str(target))
        real_perform(mode, source, target)

    monkeypatch.setattr(apply_module, "_perform", flaky)
    plan = plan_for(tmp_path, "Lost.S01E01.mkv", "Lost.S01E02.mkv", "Lost.S01E03.mkv")
    result = apply_plan(plan, journal)

    assert not result.ok and result.done == 1
    assert "Access is denied" in (result.error or "")
    run = journal.get_run(result.run_id)
    assert run is not None and run.status == "failed"
    assert [op.state for op in journal.operations(result.run_id)] == ["done", "failed"]


def test_target_that_appears_after_planning_is_not_overwritten(
    tmp_path: Path, journal: Journal
) -> None:
    plan = plan_for(tmp_path, "Lost.S01E01.mkv")
    target = plan.operations[0].target
    target.parent.mkdir(parents=True)
    target.write_text("someone else's file", encoding="utf-8")

    result = apply_plan(plan, journal)
    assert not result.ok
    assert target.read_text(encoding="utf-8") == "someone else's file"


def test_created_folders_are_recorded_top_down(tmp_path: Path, journal: Journal) -> None:
    (tmp_path / "lib").mkdir()
    result = apply_plan(plan_for(tmp_path, "Lost.S01E01.mkv"), journal)
    lib = (tmp_path / "lib").resolve()
    assert journal.created_dirs(result.run_id) == [lib / "Lost", lib / "Lost" / "Season 01"]


def test_failed_copy_leaves_no_partial_file(
    tmp_path: Path, journal: Journal, monkeypatch: pytest.MonkeyPatch
) -> None:
    def broken_copy(source, dest):
        Path(dest).write_text("half", encoding="utf-8")
        raise OSError(errno.ENOSPC, "No space left on device", str(dest))

    monkeypatch.setattr(apply_module.shutil, "copy2", broken_copy)
    result = apply_plan(plan_for(tmp_path, "Lost.S01E01.mkv"), journal, "copy")
    assert not result.ok and "No space" in (result.error or "")
    assert not [p for p in (tmp_path / "lib").rglob("*") if p.is_file()]


def test_cross_device_link_error_suggests_copy_mode() -> None:
    exc = OSError(errno.EXDEV, "Invalid cross-device link", "D:/lib/x.mkv")
    assert "--mode copy" in describe_error(exc, "link")
    assert "--mode copy" not in describe_error(exc, "rename")


def test_rename_falls_back_to_move_across_devices(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = tmp_path / "a.mkv"
    source.write_text("x", encoding="utf-8")
    target = tmp_path / "b.mkv"

    def cross_device(*args):
        raise OSError(errno.EXDEV, "Invalid cross-device link")

    monkeypatch.setattr(apply_module.os, "rename", cross_device)
    apply_module._perform("rename", source, target)
    assert target.exists() and not source.exists()


def test_link_target_shares_inode_with_source(tmp_path: Path, journal: Journal) -> None:
    plan = plan_for(tmp_path, "Lost.S01E01.mkv")
    apply_plan(plan, journal)
    assert os.stat(plan.operations[0].target).st_nlink == 2
