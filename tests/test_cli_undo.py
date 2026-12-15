import re
from pathlib import Path

import pytest
from typer.testing import CliRunner

from reshelf.cli import app

runner = CliRunner()


@pytest.fixture
def setup(tmp_path: Path) -> tuple[Path, Path, Path]:
    src = tmp_path / "src"
    src.mkdir()
    (src / "Lost.S01E01.mkv").write_text("video", encoding="utf-8")
    return src, tmp_path / "lib", tmp_path / "j.db"


def apply(src: Path, lib: Path, journal: Path) -> None:
    result = runner.invoke(
        app,
        [
            "apply",
            str(src),
            "-d",
            str(lib),
            "-p",
            "{show}.S{season}E{episode}*",
            "--journal",
            str(journal),
            "--yes",
        ],
    )
    assert result.exit_code == 0, result.output


def test_undo_latest_run(setup: tuple[Path, Path, Path]) -> None:
    src, lib, journal = setup
    apply(src, lib, journal)
    result = runner.invoke(app, ["undo", "--journal", str(journal), "--yes"])
    assert result.exit_code == 0, result.output
    assert "Undid 1 file(s) from run 1." in result.output
    assert not lib.exists()
    assert (src / "Lost.S01E01.mkv").exists()


def test_undo_asks_first(setup: tuple[Path, Path, Path]) -> None:
    src, lib, journal = setup
    apply(src, lib, journal)
    result = runner.invoke(app, ["undo", "1", "--journal", str(journal)], input="n\n")
    assert result.exit_code == 1
    assert "Undo run 1?" in result.output
    assert lib.exists()


def test_undo_reports_kept_files(setup: tuple[Path, Path, Path]) -> None:
    src, lib, journal = setup
    apply(src, lib, journal)
    (src / "Lost.S01E01.mkv").unlink()
    result = runner.invoke(app, ["undo", "1", "--journal", str(journal), "--yes"])
    assert result.exit_code == 1
    assert "Kept 1 file(s)" in result.output
    assert "only copy" in result.output


def test_undo_errors(setup: tuple[Path, Path, Path]) -> None:
    src, lib, journal = setup
    result = runner.invoke(app, ["undo", "--journal", str(journal)])
    assert result.exit_code == 1 and "no journal yet" in result.output
    assert not journal.exists()

    apply(src, lib, journal)
    result = runner.invoke(app, ["undo", "7", "--journal", str(journal)])
    assert result.exit_code == 1 and "Run 7 doesn't exist" in result.output


def test_history_lists_runs(setup: tuple[Path, Path, Path]) -> None:
    src, lib, journal = setup
    assert "No runs yet." in runner.invoke(app, ["history", "--journal", str(journal)]).output

    apply(src, lib, journal)
    runner.invoke(app, ["undo", "--journal", str(journal), "--yes"])
    result = runner.invoke(app, ["history", "--journal", str(journal)])
    assert result.exit_code == 0
    assert "undone" in result.output
    assert "link" in result.output


def test_history_shows_short_local_time(setup: tuple[Path, Path, Path]) -> None:
    src, lib, journal = setup
    apply(src, lib, journal)
    output = runner.invoke(app, ["history", "--journal", str(journal)]).output
    assert re.search(r"\d{4}-\d\d-\d\d \d\d:\d\d", output)
    assert "+00:00" not in output
