import os
from pathlib import Path

from reshelf.patterns import compile_pattern
from reshelf.planner import build_plan, scan
from reshelf.presets import get_preset

PATTERN = compile_pattern("{show}.S{season}E{episode}*")
PLEX = get_preset("plex")


def touch(root: Path, *names: str) -> None:
    for name in names:
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(name.encode())


def targets(plan) -> dict[str, str]:
    return {
        op.source.relative_to(plan.source_root).as_posix(): op.target.relative_to(
            plan.dest_root
        ).as_posix()
        for op in plan.operations
    }


def test_plans_videos_recursively(tmp_path: Path) -> None:
    src, dest = tmp_path / "src", tmp_path / "lib"
    touch(src, "Lost.S01E01.720p.mkv", "nested/Lost.S01E02.mp4")
    plan = build_plan(src, dest, PATTERN, PLEX)
    assert plan.ok
    assert targets(plan) == {
        "Lost.S01E01.720p.mkv": "Lost/Season 01/Lost - s01e01.mkv",
        "nested/Lost.S01E02.mp4": "Lost/Season 01/Lost - s01e02.mp4",
    }


def test_companions_follow_their_video_with_language_suffix(tmp_path: Path) -> None:
    src = tmp_path / "src"
    touch(src, "Lost.S01E01.mkv", "Lost.S01E01.en.srt", "Lost.S01E01.nfo", "orphan.srt")
    plan = build_plan(src, tmp_path / "lib", PATTERN, PLEX)
    assert targets(plan) == {
        "Lost.S01E01.mkv": "Lost/Season 01/Lost - s01e01.mkv",
        "Lost.S01E01.en.srt": "Lost/Season 01/Lost - s01e01.en.srt",
        "Lost.S01E01.nfo": "Lost/Season 01/Lost - s01e01.nfo",
    }
    companion = next(op for op in plan.operations if op.source.suffix == ".srt")
    assert companion.companion_of == src.resolve() / "Lost.S01E01.mkv"


def test_companion_goes_to_longest_matching_video(tmp_path: Path) -> None:
    src = tmp_path / "src"
    touch(src, "Lost.S01E01.mkv", "Lost.S01E02.Extended.mkv", "Lost.S01E02.Extended.srt")
    plan = build_plan(src, tmp_path / "lib", PATTERN, PLEX)
    assert targets(plan)["Lost.S01E02.Extended.srt"] == "Lost/Season 01/Lost - s01e02.srt"


def test_unmatched_videos_are_reported_and_other_files_ignored(tmp_path: Path) -> None:
    src = tmp_path / "src"
    touch(src, "Lost.S01E01.mkv", "holiday.mp4", "readme.txt")
    plan = build_plan(src, tmp_path / "lib", PATTERN, PLEX)
    assert plan.unmatched == [src.resolve() / "holiday.mp4"]
    assert len(plan.operations) == 1


def test_duplicate_targets_conflict_case_insensitively(tmp_path: Path) -> None:
    src = tmp_path / "src"
    touch(src, "a/Lost.S01E01.mkv", "b/LOST.s01e01.MKV")
    plan = build_plan(src, tmp_path / "lib", PATTERN, PLEX)
    assert not plan.ok
    assert len(plan.conflicts) == 1
    assert len(plan.conflicts[0].sources) == 2
    assert plan.operations == []


def test_existing_different_target_conflicts(tmp_path: Path) -> None:
    src, dest = tmp_path / "src", tmp_path / "lib"
    touch(src, "Lost.S01E01.mkv")
    touch(dest, "Lost/Season 01/Lost - s01e01.mkv")
    plan = build_plan(src, dest, PATTERN, PLEX)
    assert [c.reason for c in plan.conflicts] == ["A different file already exists here."]


def test_already_linked_file_is_skipped(tmp_path: Path) -> None:
    src, dest = tmp_path / "src", tmp_path / "lib"
    touch(src, "Lost.S01E01.mkv")
    target = dest / "Lost/Season 01/Lost - s01e01.mkv"
    target.parent.mkdir(parents=True)
    os.link(src / "Lost.S01E01.mkv", target)
    plan = build_plan(src, dest, PATTERN, PLEX)
    assert plan.ok
    assert plan.operations == []
    assert plan.skipped == [src.resolve() / "Lost.S01E01.mkv"]


def test_in_place_file_already_named_is_skipped(tmp_path: Path) -> None:
    root = tmp_path / "lib"
    touch(root, "Lost/Season 01/Lost - s01e01.mkv")
    pattern = compile_pattern("{show}/Season {season}/* - s*e{episode}")
    plan = build_plan(root, root, pattern, PLEX)
    assert plan.ok and plan.operations == []
    assert len(plan.skipped) == 1


def test_destination_inside_source_is_not_scanned(tmp_path: Path) -> None:
    src = tmp_path / "src"
    touch(src, "Lost.S01E01.mkv", "Plex/Lost.S01E09.mkv")
    plan = build_plan(src, src / "Plex", PATTERN, PLEX)
    assert list(targets(plan)) == ["Lost.S01E01.mkv"]


def test_long_target_paths_are_warned(tmp_path: Path) -> None:
    src = tmp_path / "src"
    touch(src, "Lost.S01E01.mkv")
    plan = build_plan(src, tmp_path / ("d" * 120) / ("e" * 120), PATTERN, PLEX)
    assert plan.ok
    assert len(plan.warnings) == 1 and "can't open paths of 260 or more" in plan.warnings[0]


def test_scan_is_sorted_and_honours_exclude(tmp_path: Path) -> None:
    touch(tmp_path, "b.mkv", "a.mkv", "skip/c.mkv")
    assert scan(tmp_path, exclude=tmp_path / "skip") == [tmp_path / "a.mkv", tmp_path / "b.mkv"]


def test_plan_reports_kind_counts_subjects_and_matches(tmp_path: Path) -> None:
    src = tmp_path / "src"
    touch(src, "Lost.S01E01.mkv", "Lost.S01E01.srt", "holiday.mp4")
    plan = build_plan(src, tmp_path / "lib", PATTERN, PLEX)
    assert plan.kind == "episode"
    assert (plan.videos_total, plan.videos_matched) == (2, 1)
    root = src.resolve()
    assert plan.subjects == {
        root / "Lost.S01E01.mkv": "Lost.S01E01",
        root / "holiday.mp4": "holiday",
    }
    video = next(op for op in plan.operations if op.companion_of is None)
    companion = next(op for op in plan.operations if op.companion_of is not None)
    assert video.match is not None and video.match.info.episode == 1
    assert companion.match is None
