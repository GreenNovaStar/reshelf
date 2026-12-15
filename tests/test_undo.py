import os
from pathlib import Path

import pytest

from reshelf.apply import PARTIAL_SUFFIX, apply_plan
from reshelf.journal import Journal, Mode
from reshelf.patterns import compile_pattern
from reshelf.planner import Plan, build_plan
from reshelf.presets import get_preset
from reshelf.undo import UndoError, undo_run

PATTERN = compile_pattern("{show}.S{season}E{episode}*")


@pytest.fixture
def journal(tmp_path: Path):
    with Journal(tmp_path / "journal.db") as db:
        yield db


def make_plan(tmp_path: Path, *names: str) -> Plan:
    src = tmp_path / "src"
    for name in names:
        path = src / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(name, encoding="utf-8")
    return build_plan(src, tmp_path / "lib", PATTERN, get_preset("plex"))


def applied(tmp_path: Path, journal: Journal, mode: Mode, *names: str) -> tuple[Plan, int]:
    plan = make_plan(tmp_path, *names)
    result = apply_plan(plan, journal, mode)
    assert result.ok
    return plan, result.run_id


def files_under(root: Path) -> list[str]:
    return sorted(p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file())


@pytest.mark.parametrize("mode", ["link", "copy"])
def test_undo_removes_created_files_and_folders(
    tmp_path: Path, journal: Journal, mode: Mode
) -> None:
    _, run_id = applied(tmp_path, journal, mode, "Lost.S01E01.mkv", "Lost.S01E01.en.srt")
    result = undo_run(journal, run_id)

    assert result.ok and result.undone == 2
    assert files_under(tmp_path / "src") == ["Lost.S01E01.en.srt", "Lost.S01E01.mkv"]
    assert not (tmp_path / "lib").exists()
    run = journal.get_run(run_id)
    assert run is not None and run.status == "undone"
    assert {op.state for op in journal.operations(run_id)} == {"undone"}


def test_undo_rename_moves_files_back(tmp_path: Path, journal: Journal) -> None:
    _, run_id = applied(tmp_path, journal, "rename", "a/Lost.S01E01.mkv", "Lost.S01E02.mkv")
    assert files_under(tmp_path / "src") == []

    assert undo_run(journal, run_id).ok
    assert files_under(tmp_path / "src") == ["Lost.S01E02.mkv", "a/Lost.S01E01.mkv"]
    assert (tmp_path / "src" / "a" / "Lost.S01E01.mkv").read_text(
        encoding="utf-8"
    ) == "a/Lost.S01E01.mkv"
    assert not (tmp_path / "lib").exists()


def test_undo_recreates_missing_source_folder_for_rename(tmp_path: Path, journal: Journal) -> None:
    _, run_id = applied(tmp_path, journal, "rename", "a/Lost.S01E01.mkv")
    (tmp_path / "src" / "a").rmdir()
    assert undo_run(journal, run_id).ok
    assert (tmp_path / "src" / "a" / "Lost.S01E01.mkv").exists()


def test_default_is_latest_undoable_run(tmp_path: Path, journal: Journal) -> None:
    _, first = applied(tmp_path, journal, "link", "Lost.S01E01.mkv")
    plan = make_plan(tmp_path, "Lost.S01E02.mkv")
    second = apply_plan(plan, journal).run_id

    assert undo_run(journal).run_id == second
    assert undo_run(journal).run_id == first
    with pytest.raises(UndoError, match="no runs to undo"):
        undo_run(journal)


def test_undoing_twice_or_unknown_run_is_an_error(tmp_path: Path, journal: Journal) -> None:
    _, run_id = applied(tmp_path, journal, "link", "Lost.S01E01.mkv")
    undo_run(journal, run_id)
    with pytest.raises(UndoError, match="already undone"):
        undo_run(journal, run_id)
    with pytest.raises(UndoError, match="doesn't exist"):
        undo_run(journal, 42)


def test_replaced_link_is_kept_then_retry_succeeds(tmp_path: Path, journal: Journal) -> None:
    plan, run_id = applied(tmp_path, journal, "link", "Lost.S01E01.mkv", "Lost.S01E02.mkv")
    replaced = plan.operations[0].target
    replaced.unlink()
    replaced.write_text("user's own file", encoding="utf-8")

    result = undo_run(journal, run_id)
    assert result.undone == 1
    assert len(result.problems) == 1 and "replaced" in result.problems[0]
    assert replaced.read_text(encoding="utf-8") == "user's own file"
    run = journal.get_run(run_id)
    assert run is not None and run.status == "partially_undone"

    replaced.unlink()
    retry = undo_run(journal, run_id)
    assert retry.ok and retry.undone == 1
    assert not (tmp_path / "lib").exists()


def test_link_kept_when_original_is_gone(tmp_path: Path, journal: Journal) -> None:
    plan, run_id = applied(tmp_path, journal, "link", "Lost.S01E01.mkv")
    plan.operations[0].source.unlink()
    result = undo_run(journal, run_id)
    assert "only copy" in result.problems[0]
    assert plan.operations[0].target.exists()


def test_modified_copy_is_kept(tmp_path: Path, journal: Journal) -> None:
    plan, run_id = applied(tmp_path, journal, "copy", "Lost.S01E01.mkv")
    plan.operations[0].target.write_text("edited and longer", encoding="utf-8")
    result = undo_run(journal, run_id)
    assert "modified" in result.problems[0]
    assert plan.operations[0].target.exists()


def test_rename_not_moved_back_over_new_file(tmp_path: Path, journal: Journal) -> None:
    plan, run_id = applied(tmp_path, journal, "rename", "Lost.S01E01.mkv")
    op = plan.operations[0]
    op.source.write_text("new download", encoding="utf-8")
    result = undo_run(journal, run_id)
    assert "original path" in result.problems[0]
    assert op.source.read_text(encoding="utf-8") == "new download"
    assert op.target.exists()


def test_rename_moves_back_even_if_edited(tmp_path: Path, journal: Journal) -> None:
    plan, run_id = applied(tmp_path, journal, "rename", "Lost.S01E01.mkv")
    plan.operations[0].target.write_text("tags edited", encoding="utf-8")
    assert undo_run(journal, run_id).ok
    assert plan.operations[0].source.read_text(encoding="utf-8") == "tags edited"


def test_folders_with_other_files_and_preexisting_folders_are_kept(
    tmp_path: Path, journal: Journal
) -> None:
    (tmp_path / "lib").mkdir()
    plan, run_id = applied(tmp_path, journal, "link", "Lost.S01E01.mkv")
    extra = plan.operations[0].target.parent / "poster.jpg"
    extra.write_text("img", encoding="utf-8")

    assert undo_run(journal, run_id).ok
    assert extra.exists()
    assert files_under(tmp_path / "lib") == ["Lost/Season 01/poster.jpg"]


def test_failed_run_can_be_undone(tmp_path: Path, journal: Journal) -> None:
    plan = make_plan(tmp_path, "Lost.S01E01.mkv", "Lost.S01E02.mkv")
    blocker = plan.operations[1].target
    blocker.parent.mkdir(parents=True)
    blocker.write_text("in the way", encoding="utf-8")
    result = apply_plan(plan, journal)
    assert not result.ok

    assert undo_run(journal, result.run_id).ok
    assert not plan.operations[0].target.exists()
    assert blocker.read_text(encoding="utf-8") == "in the way"


def crashed_run(journal: Journal, mode: Mode, source: Path, target: Path) -> int:
    """A run whose process died after journaling an operation as pending."""
    run_id = journal.start_run(
        mode=mode,
        source_root=source.parent,
        dest_root=target.parent,
        preset="plex",
        pattern="p",
    )
    journal.add_operation(run_id, 0, source, target)
    return run_id


def test_interrupted_link_is_undone(tmp_path: Path, journal: Journal) -> None:
    source, target = tmp_path / "a.mkv", tmp_path / "b.mkv"
    source.write_text("x", encoding="utf-8")
    os.link(source, target)
    assert undo_run(journal, crashed_run(journal, "link", source, target)).ok
    assert source.exists() and not target.exists()


def test_interrupted_copy_removes_partial_and_finished_copy(
    tmp_path: Path, journal: Journal
) -> None:
    source, target = tmp_path / "a.mkv", tmp_path / "b.mkv"
    source.write_text("x", encoding="utf-8")
    partial = Path(str(target) + PARTIAL_SUFFIX)
    partial.write_text("x", encoding="utf-8")
    assert undo_run(journal, crashed_run(journal, "copy", source, target)).ok
    assert not partial.exists()


def test_interrupted_copy_keeps_unrecognized_target(tmp_path: Path, journal: Journal) -> None:
    source, target = tmp_path / "a.mkv", tmp_path / "b.mkv"
    source.write_text("x", encoding="utf-8")
    target.write_text("different", encoding="utf-8")
    result = undo_run(journal, crashed_run(journal, "copy", source, target))
    assert "can't confirm" in result.problems[0]
    assert target.exists()


@pytest.mark.parametrize("moved", [True, False])
def test_interrupted_rename(tmp_path: Path, journal: Journal, moved: bool) -> None:
    source, target = tmp_path / "a.mkv", tmp_path / "b.mkv"
    (target if moved else source).write_text("x", encoding="utf-8")
    assert undo_run(journal, crashed_run(journal, "rename", source, target)).ok
    assert source.exists() and not target.exists()
