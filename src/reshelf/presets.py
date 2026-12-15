"""Target naming layouts for media servers."""

import re
from dataclasses import dataclass
from pathlib import PurePosixPath

from reshelf.patterns import MediaInfo

_ILLEGAL = re.compile(r'[<>"/\\|?*\x00-\x1f]')
_RESERVED = re.compile(r"^(con|prn|aux|nul|com[1-9]|lpt[1-9])(\..*)?$", re.IGNORECASE)


class UnknownPresetError(KeyError):
    pass


@dataclass(frozen=True)
class Preset:
    name: str
    description: str
    lowercase_code: bool
    # Separator between the two episode numbers of a multi-episode file: "-" gives
    # S01E01-E02, "" gives S01E01E02.
    range_separator: str
    # Separator between the series name and the episode code.
    code_separator: str

    def episode_code(self, info: MediaInfo) -> str:
        season = info.season if info.season is not None else 1
        code = f"S{season:02d}E{info.episode:02d}"
        if info.episode_end is not None and info.episode is not None:
            if info.episode_end > info.episode:
                code += f"{self.range_separator}E{info.episode_end:02d}"
        return code.lower() if self.lowercase_code else code

    def target(self, info: MediaInfo, extension: str) -> PurePosixPath:
        """Path of the renamed file, relative to the destination library folder."""
        ext = extension.lower()
        if info.kind == "movie":
            name = _with_year(info.title or "", info.year)
            folder = sanitize_component(name)
            return PurePosixPath(folder, sanitize_component(name + ext))

        series = _with_year(info.show or "", info.year)
        season = info.season if info.season is not None else 1
        file_name = f"{series}{self.code_separator}{self.episode_code(info)}"
        if info.episode_title:
            file_name += f" - {info.episode_title}"
        return PurePosixPath(
            sanitize_component(series),
            f"Season {season:02d}",
            sanitize_component(file_name + ext),
        )


PRESETS: dict[str, Preset] = {
    p.name: p
    for p in (
        Preset(
            name="plex",
            description="Plex: Show (Year)/Season 01/Show (Year) - s01e01 - Title.ext",
            lowercase_code=True,
            range_separator="-",
            code_separator=" - ",
        ),
        Preset(
            name="jellyfin",
            description="Jellyfin / Emby: Show (Year)/Season 01/Show (Year) S01E01 - Title.ext",
            lowercase_code=False,
            range_separator="-",
            code_separator=" ",
        ),
        Preset(
            name="kodi",
            description="Kodi: Show (Year)/Season 01/Show (Year) S01E01E02 - Title.ext",
            lowercase_code=False,
            range_separator="",
            code_separator=" ",
        ),
    )
}


def get_preset(name: str) -> Preset:
    try:
        return PRESETS[name.lower()]
    except KeyError:
        raise UnknownPresetError(
            f"Unknown preset '{name}'. Available: {', '.join(PRESETS)}."
        ) from None


def sanitize_component(name: str) -> str:
    """Make one path component valid on Windows (and therefore everywhere)."""
    # "Star Wars: A New Hope" reads better as "Star Wars - A New Hope" than with the colon dropped.
    text = re.sub(r"\s*:\s*", " - ", name)
    text = _ILLEGAL.sub("", text)
    text = re.sub(r"\s+", " ", text).strip().rstrip(". ")
    if not text:
        return "_"
    if _RESERVED.match(text):
        return "_" + text
    return text


def _with_year(name: str, year: int | None) -> str:
    return f"{name} ({year})" if year else name
