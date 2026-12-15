from pathlib import PurePosixPath

import pytest

from reshelf.patterns import MediaInfo
from reshelf.presets import PRESETS, UnknownPresetError, get_preset, sanitize_component

EPISODE = MediaInfo(kind="episode", show="Lost", year=2004, season=1, episode=1)
MULTI = MediaInfo(
    kind="episode", show="Lost", season=1, episode=1, episode_end=2, episode_title="Pilot"
)
MOVIE = MediaInfo(kind="movie", title="Heat", year=1995)


@pytest.mark.parametrize(
    ("preset", "info", "expected"),
    [
        ("plex", EPISODE, "Lost (2004)/Season 01/Lost (2004) - s01e01.mkv"),
        ("plex", MULTI, "Lost/Season 01/Lost - s01e01-e02 - Pilot.mkv"),
        ("jellyfin", EPISODE, "Lost (2004)/Season 01/Lost (2004) S01E01.mkv"),
        ("jellyfin", MULTI, "Lost/Season 01/Lost S01E01-E02 - Pilot.mkv"),
        ("kodi", EPISODE, "Lost (2004)/Season 01/Lost (2004) S01E01.mkv"),
        ("kodi", MULTI, "Lost/Season 01/Lost S01E01E02 - Pilot.mkv"),
        ("plex", MOVIE, "Heat (1995)/Heat (1995).mkv"),
        ("jellyfin", MOVIE, "Heat (1995)/Heat (1995).mkv"),
        ("kodi", MOVIE, "Heat (1995)/Heat (1995).mkv"),
    ],
)
def test_preset_targets(preset: str, info: MediaInfo, expected: str) -> None:
    assert get_preset(preset).target(info, ".MKV") == PurePosixPath(expected)


def test_specials_and_three_digit_episodes() -> None:
    info = MediaInfo(kind="episode", show="One Piece", season=0, episode=101)
    assert get_preset("plex").target(info, ".mkv") == PurePosixPath(
        "One Piece/Season 00/One Piece - s00e101.mkv"
    )


def test_episode_end_not_after_start_is_ignored() -> None:
    info = MediaInfo(kind="episode", show="X", season=1, episode=3, episode_end=3)
    assert get_preset("jellyfin").episode_code(info) == "S01E03"


def test_target_components_are_sanitized() -> None:
    info = MediaInfo(kind="movie", title="Star Wars: Episode IV?", year=1977)
    assert get_preset("plex").target(info, ".mp4") == PurePosixPath(
        "Star Wars - Episode IV (1977)/Star Wars - Episode IV (1977).mp4"
    )


def test_lookup_is_case_insensitive_and_lists_presets() -> None:
    assert get_preset("PLEX").name == "plex"
    assert set(PRESETS) == {"plex", "jellyfin", "kodi"}


def test_unknown_preset() -> None:
    with pytest.raises(UnknownPresetError, match="Available: plex, jellyfin, kodi"):
        get_preset("winamp")


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ('What "If"?', "What If"),
        ("AC/DC <Live>|", "ACDC Live"),
        ("Trailing dots...", "Trailing dots"),
        ("  spaced  out  ", "spaced out"),
        ("CON", "_CON"),
        ("nul.mkv", "_nul.mkv"),
        ("Console", "Console"),
        ("???", "_"),
    ],
)
def test_sanitize_component(raw: str, expected: str) -> None:
    assert sanitize_component(raw) == expected
