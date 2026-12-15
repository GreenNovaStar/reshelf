from pathlib import Path

import pytest
from typer.testing import CliRunner

from reshelf.cli import app
from reshelf.journal import Journal

runner = CliRunner()
PATTERN = "{show}.S{season}E{episode}*"


@pytest.fixture
def library(tmp_path: Path) -> Path:
    src = tmp_path / "src"
    src.mkdir()
    (src / "Lost.S01E01.mkv").write_text("video", encoding="utf-8")
    return src


def apply_args(tmp_path: Path, src: Path, *extra: str) -> list[str]:
    return [
        "apply",
        str(src),
        "-d",
        str(tmp_path / "lib"),
        "-p",
        PATTERN,
        "--journal",
        str(tmp_path / "j.db"),
        *extra,
    ]


def test_apply_with_yes_links_files_and_records_run(tmp_path: Path, library: Path) -> None:
    result = runner.invoke(app, apply_args(tmp_path, library, "--yes"))
    assert result.exit_code == 0, result.output
    assert "Run 1: 1 file(s) done." in result.output
    assert "reshelf undo 1" in result.output
    target = tmp_path / "lib" / "Lost" / "Season 01" / "Lost - s01e01.mkv"
    assert target.samefile(library / "Lost.S01E01.mkv")
    with Journal(tmp_path / "j.db") as db:
        assert [r.status for r in db.runs()] == ["applied"]


def test_apply_asks_and_declining_changes_nothing(tmp_path: Path, library: Path) -> None:
    result = runner.invoke(app, apply_args(tmp_path, library), input="n\n")
    assert result.exit_code == 1
    assert "Apply 1 change(s) using link?" in result.output
    assert not (tmp_path / "lib").exists()


def test_apply_confirming_proceeds(tmp_path: Path, library: Path) -> None:
    result = runner.invoke(app, apply_args(tmp_path, library, "--mode", "copy"), input="y\n")
    assert result.exit_code == 0, result.output
    target = tmp_path / "lib" / "Lost" / "Season 01" / "Lost - s01e01.mkv"
    assert not target.samefile(library / "Lost.S01E01.mkv")


def test_apply_refuses_conflicts(tmp_path: Path, library: Path) -> None:
    (library / "dup").mkdir()
    (library / "dup" / "Lost.S01E01.mkv").write_text("other", encoding="utf-8")
    result = runner.invoke(app, apply_args(tmp_path, library, "--yes"))
    assert result.exit_code == 1
    assert "Resolve the conflicts" in result.output
    assert not (tmp_path / "lib").exists()


def test_apply_with_nothing_to_do(tmp_path: Path) -> None:
    src = tmp_path / "src"
    src.mkdir()
    result = runner.invoke(app, apply_args(tmp_path, src, "--yes"))
    assert result.exit_code == 0
    assert "Nothing to do." in result.output


def test_journal_location_from_environment(tmp_path: Path, library: Path) -> None:
    journal = tmp_path / "env.db"
    result = runner.invoke(
        app,
        ["apply", str(library), "-d", str(tmp_path / "lib"), "-p", PATTERN, "--yes"],
        env={"RESHELF_JOURNAL": str(journal)},
    )
    assert result.exit_code == 0, result.output
    assert journal.exists()


def test_apply_rejects_unknown_mode(tmp_path: Path, library: Path) -> None:
    result = runner.invoke(app, apply_args(tmp_path, library, "--mode", "teleport"))
    assert result.exit_code == 2
