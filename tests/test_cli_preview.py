import io
import sys
from pathlib import Path

import pytest
from typer.testing import CliRunner

from reshelf.cli import app, main

runner = CliRunner()


def make_files(root: Path, *names: str) -> None:
    for name in names:
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(name, encoding="utf-8")


def run_preview(src: Path, dest: Path, *extra: str):
    return runner.invoke(
        app,
        [
            "preview",
            str(src),
            "--dest",
            str(dest),
            "--pattern",
            "{show}.S{season}E{episode}*",
            *extra,
        ],
    )


def test_preview_lists_renames_without_changing_files(tmp_path: Path) -> None:
    src, dest = tmp_path / "src", tmp_path / "lib"
    make_files(src, "Lost.S01E01.mkv", "Lost.S01E01.en.srt", "home-video.mp4")
    result = run_preview(src, dest)
    assert result.exit_code == 0, result.output
    assert "Lost/Season 01/Lost - s01e01.mkv" in result.output
    assert "Lost/Season 01/Lost - s01e01.en.srt" in result.output
    assert "home-video.mp4" in result.output
    assert "2 to rename, 0 already in place, 1 unmatched, 0 conflicts." in result.output
    assert not dest.exists()
    assert sorted(p.name for p in src.iterdir()) == [
        "Lost.S01E01.en.srt",
        "Lost.S01E01.mkv",
        "home-video.mp4",
    ]


def test_preview_uses_chosen_preset(tmp_path: Path) -> None:
    src = tmp_path / "src"
    make_files(src, "Lost.S01E01.mkv")
    result = run_preview(src, tmp_path / "lib", "--preset", "jellyfin")
    assert "Lost S01E01.mkv" in result.output


def test_preview_regex_pattern(tmp_path: Path) -> None:
    src = tmp_path / "src"
    make_files(src, "Fargo.2x04.mkv")
    result = runner.invoke(
        app,
        [
            "preview",
            str(src),
            "-d",
            str(tmp_path / "lib"),
            "-p",
            r"(?P<show>\w+)\.(?P<season>\d)x(?P<episode>\d+)",
            "--regex",
        ],
    )
    assert result.exit_code == 0, result.output
    assert "Fargo - s02e04.mkv" in result.output


def test_preview_exits_1_on_conflicts(tmp_path: Path) -> None:
    src = tmp_path / "src"
    make_files(src, "a/Lost.S01E01.mkv", "b/Lost.S01E01.mkv")
    result = run_preview(src, tmp_path / "lib")
    assert result.exit_code == 1
    assert "Conflicts (1)" in result.output


def test_preview_exits_2_on_bad_pattern(tmp_path: Path) -> None:
    result = runner.invoke(
        app, ["preview", str(tmp_path), "-d", str(tmp_path / "lib"), "-p", "{nope}"]
    )
    assert result.exit_code == 2
    assert "Unknown field" in result.output


def test_preview_exits_2_on_unknown_preset(tmp_path: Path) -> None:
    result = run_preview(tmp_path, tmp_path / "lib", "--preset", "winamp")
    assert result.exit_code == 2
    assert "Unknown preset" in result.output


def test_presets_command_lists_all() -> None:
    result = runner.invoke(app, ["presets"])
    assert result.exit_code == 0
    for name in ("plex", "jellyfin", "kodi"):
        assert name in result.output


def test_preview_shows_bracketed_names_literally(tmp_path: Path) -> None:
    src = tmp_path / "src"
    make_files(src, "[Grp] Frieren - 07 [1080p].mkv", "[Grp] notes [x].mp4")
    result = runner.invoke(
        app, ["preview", str(src), "-d", str(tmp_path / "lib"), "-p", "[*] {show} - {episode} *"]
    )
    assert result.exit_code == 0, result.output
    assert "[Grp] Frieren - 07 [1080p].mkv" in result.output
    assert "[Grp] notes [x].mp4" in result.output


def test_main_survives_console_that_cannot_encode_file_names(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    src = tmp_path / "src"
    make_files(src, "進撃.S01E01.mkv")
    stdout = io.TextIOWrapper(io.BytesIO(), encoding="cp1252")
    monkeypatch.setattr(sys, "stdout", stdout)
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "reshelf",
            "preview",
            str(src),
            "-d",
            str(tmp_path / "lib"),
            "-p",
            "{show}.S{season}E{episode}",
        ],
    )
    with pytest.raises(SystemExit) as exc:
        main()
    assert exc.value.code == 0
    stdout.flush()
    assert b"??.S01E01.mkv" in stdout.buffer.getvalue()


def test_preview_regex_with_non_numeric_number_field_does_not_crash(tmp_path: Path) -> None:
    src = tmp_path / "src"
    src.mkdir()
    (src / "Show.SxxE01.mkv").write_text("v", encoding="utf-8")
    (src / "Show.S01E02.mkv").write_text("v", encoding="utf-8")
    result = CliRunner().invoke(
        app,
        [
            "preview",
            str(src),
            "--dest",
            str(tmp_path / "lib"),
            "--regex",
            "--pattern",
            r"(?P<show>.+)\.S(?P<season>\w+)E(?P<episode>\d+)",
        ],
        env={"COLUMNS": "200"},
    )
    assert result.exception is None or isinstance(result.exception, SystemExit), result.exception
    assert result.exit_code == 0, result.output
    assert "Show - s01e02.mkv" in result.output
    assert "Show.SxxE01.mkv" in result.output  # listed as not matching
