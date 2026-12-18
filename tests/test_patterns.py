import re
from pathlib import PurePath

import pytest

from reshelf.patterns import MediaInfo, PatternError, clean_text, compile_pattern


def test_template_extracts_episode_fields() -> None:
    p = compile_pattern("{show}.S{season}E{episode}.*")
    info = p.match(PurePath("The.Office.S02E05.720p.WEB.mkv"))
    assert info == MediaInfo(kind="episode", show="The Office", season=2, episode=5)


def test_template_is_case_insensitive() -> None:
    p = compile_pattern("{show}.S{season}E{episode}")
    assert p.match(PurePath("show.s01e01.mkv")) is not None


def test_template_escapes_literal_regex_characters() -> None:
    p = compile_pattern("[{show}] - {episode} (*)")
    info = p.match(PurePath("[Frieren] - 07 (1080p).mkv"))
    assert info is not None
    assert info.show == "Frieren"
    assert info.episode == 7
    assert p.match(PurePath("XFrierenX - 07 (1080p).mkv")) is None


def test_template_must_match_whole_stem() -> None:
    p = compile_pattern("{show} - {episode}")
    assert p.match(PurePath("Show - 07 extra.mkv")) is None


def test_season_defaults_to_one() -> None:
    info = compile_pattern("{show} - {episode}").match(PurePath("Frieren - 03.mkv"))
    assert info is not None and info.season == 1


def test_multi_episode_and_episode_title() -> None:
    p = compile_pattern("{show} S{season}E{episode}-E{episode_end} - {episode_title}")
    info = p.match(PurePath("Lost S01E01-E02 - Pilot.mkv"))
    assert info == MediaInfo(
        kind="episode", show="Lost", season=1, episode=1, episode_end=2, episode_title="Pilot"
    )


def test_movie_template() -> None:
    info = compile_pattern("{title} ({year})").match(PurePath("Blade Runner (1982).mp4"))
    assert info == MediaInfo(kind="movie", title="Blade Runner", year=1982)


def test_regex_with_named_groups_searches() -> None:
    p = compile_pattern(r"(?P<show>.+?)\.(?P<season>\d)x(?P<episode>\d\d)", regex=True)
    info = p.match(PurePath("Fargo.2x04.HDTV.mkv"))
    assert info == MediaInfo(kind="episode", show="Fargo", season=2, episode=4)


def test_regex_optional_group_that_did_not_match_is_ignored() -> None:
    p = compile_pattern(r"(?P<title>[^(]+?)(?: \((?P<year>\d{4})\))?$", regex=True)
    assert p.match(PurePath("Heat.mkv")) == MediaInfo(kind="movie", title="Heat")


def test_path_pattern_matches_relative_path() -> None:
    p = compile_pattern("{show}/Season {season}/*E{episode}*")
    info = p.match(PurePath("Severance/Season 2/sev.e03.mkv"))
    assert info == MediaInfo(kind="episode", show="Severance", season=2, episode=3)


def test_non_path_pattern_ignores_folders() -> None:
    p = compile_pattern("{title} ({year})")
    info = p.match(PurePath("downloads/misc/Heat (1995).mkv"))
    assert info is not None and info.title == "Heat"


def test_no_match_returns_none() -> None:
    assert compile_pattern("{show}.S{season}E{episode}").match(PurePath("notes.txt")) is None


@pytest.mark.parametrize(
    ("source", "regex", "message"),
    [
        ("", False, "empty"),
        ("{show}.{bogus}", False, "Unknown field"),
        (r"(?P<bogus>.+)", True, "Unknown field"),
        ("{season}x{episode}", False, "{show}"),
        ("{show} {title} S{season}E{episode}", False, "{title} is for movies"),
        ("{title} - {episode_title}", False, "episode fields"),
        ("{year}", False, "episode"),
        (r"(?P<title>.+", True, "Invalid pattern"),
        ("{show}.{episode}.{episode}", False, "Invalid pattern"),
    ],
)
def test_invalid_patterns_are_rejected(source: str, regex: bool, message: str) -> None:
    with pytest.raises(PatternError, match=re.escape(message)):
        compile_pattern(source, regex=regex)


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("The.Office", "The Office"),
        ("Breaking_Bad", "Breaking Bad"),
        ("Mr. Robot", "Mr. Robot"),
        ("  Show  Name - ", "Show Name"),
    ],
)
def test_clean_text(raw: str, expected: str) -> None:
    assert clean_text(raw) == expected


def test_match_details_reports_field_spans_in_subject() -> None:
    p = compile_pattern("{show}.S{season}E{episode}*")
    details = p.match_details(PurePath("The.Office.S02E05.720p.mkv"))
    assert details is not None
    assert details.subject == "The.Office.S02E05.720p"
    assert details.spans == {"show": (0, 10), "season": (12, 14), "episode": (15, 17)}
    assert {k: details.subject[a:b] for k, (a, b) in details.spans.items()} == {
        "show": "The.Office",
        "season": "02",
        "episode": "05",
    }
    assert details.info.show == "The Office"


def test_match_details_spans_cover_path_for_path_patterns() -> None:
    p = compile_pattern("{show}/Season {season}/*E{episode}*")
    details = p.match_details(PurePath("Severance/Season 2/sev.e03.mkv"))
    assert details is not None
    assert details.subject == "Severance/Season 2/sev.e03"
    assert details.subject[slice(*details.spans["show"])] == "Severance"
    assert details.subject[slice(*details.spans["episode"])] == "03"


def test_match_details_omits_unmatched_optional_groups() -> None:
    p = compile_pattern(r"(?P<title>[^(]+?)(?: \((?P<year>\d{4})\))?$", regex=True)
    details = p.match_details(PurePath("Heat.mkv"))
    assert details is not None and set(details.spans) == {"title"}


def test_subject_without_match() -> None:
    p = compile_pattern("{show}.S{season}E{episode}")
    assert p.subject(PurePath("dir/holiday.mp4")) == "holiday"
    assert p.match_details(PurePath("dir/holiday.mp4")) is None


def test_regex_number_field_with_non_digits_does_not_match() -> None:
    p = compile_pattern(r"(?P<show>.+)\.S(?P<season>\w+)E(?P<episode>\d+)", regex=True)
    assert p.match(PurePath("Show.SxxE01.mkv")) is None
    assert p.match(PurePath("Show.S02E01.mkv")) == MediaInfo(
        kind="episode", show="Show", season=2, episode=1
    )


def test_regex_empty_number_capture_counts_as_missing() -> None:
    p = compile_pattern(r"(?P<show>.+)\.S(?P<season>\d*)E(?P<episode>\d+)", regex=True)
    assert p.match(PurePath("Show.SE01.mkv")) == MediaInfo(
        kind="episode", show="Show", season=1, episode=1
    )
    details = p.match_details(PurePath("Show.SE01.mkv"))
    assert details is not None and details.spans.keys() == {"show", "episode"}
