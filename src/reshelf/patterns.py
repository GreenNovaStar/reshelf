"""User-defined filename patterns: templates or regexes with named groups."""

import re
from dataclasses import dataclass
from pathlib import PurePath
from typing import Literal

MediaKind = Literal["episode", "movie"]

TEXT_FIELDS = frozenset({"show", "title", "episode_title"})
NUMBER_FIELDS = frozenset({"year", "season", "episode", "episode_end"})
FIELDS = TEXT_FIELDS | NUMBER_FIELDS

_EPISODE_ONLY = frozenset({"show", "season", "episode", "episode_end", "episode_title"})

# Lazy text fields let the literal text around them decide where they end.
_FIELD_REGEX = {
    "show": r".+?",
    "title": r".+?",
    "episode_title": r".+?",
    "year": r"\d{4}",
    "season": r"\d{1,4}",
    "episode": r"\d{1,4}",
    "episode_end": r"\d{1,4}",
}

_TEMPLATE_TOKEN = re.compile(r"\{(\w+)\}|\*")


class PatternError(ValueError):
    """The pattern is malformed or uses fields that can't describe media."""


@dataclass(frozen=True)
class MediaInfo:
    kind: MediaKind
    show: str | None = None
    title: str | None = None
    year: int | None = None
    season: int | None = None
    episode: int | None = None
    episode_end: int | None = None
    episode_title: str | None = None


@dataclass(frozen=True)
class Pattern:
    source: str
    regex: re.Pattern[str]
    kind: MediaKind
    is_regex: bool
    # Patterns with "/" see the folder structure, e.g. "{show}/Season {season}/*E{episode}".
    matches_path: bool

    def match(self, relative_path: PurePath) -> MediaInfo | None:
        """Extract media info from a file path relative to the library root."""
        without_ext = relative_path.with_suffix("")
        subject = without_ext.as_posix() if self.matches_path else without_ext.name
        m = self.regex.fullmatch(subject) if not self.is_regex else self.regex.search(subject)
        if m is None:
            return None
        values = {k: v for k, v in m.groupdict().items() if v is not None}
        fields: dict[str, str | int] = {}
        for name, raw in values.items():
            if name in NUMBER_FIELDS:
                fields[name] = int(raw)
            else:
                text = clean_text(raw)
                if text:
                    fields[name] = text
        if self.kind == "episode":
            if "show" not in fields or "episode" not in fields:
                return None
            fields.setdefault("season", 1)
        elif "title" not in fields:
            return None
        return MediaInfo(kind=self.kind, **fields)  # type: ignore[arg-type]


def clean_text(raw: str) -> str:
    """Turn scene-style names like 'The.Office_US' into 'The Office US'.

    Dots are only treated as separators when the value has no spaces, so
    names such as 'Mr. Robot' survive.
    """
    text = raw.replace("_", " ")
    if " " not in text.strip():
        text = text.replace(".", " ")
    text = re.sub(r"\s+", " ", text)
    return text.strip(" -")


def template_to_regex(template: str) -> str:
    parts: list[str] = []
    pos = 0
    for token in _TEMPLATE_TOKEN.finditer(template):
        parts.append(re.escape(template[pos : token.start()]))
        name = token.group(1)
        if name is None:
            parts.append(r".*?")
        else:
            if name not in _FIELD_REGEX:
                raise PatternError(_unknown_fields_message({name}))
            parts.append(f"(?P<{name}>{_FIELD_REGEX[name]})")
        pos = token.end()
    parts.append(re.escape(template[pos:]))
    return "".join(parts)


def compile_pattern(source: str, *, regex: bool = False) -> Pattern:
    """Compile a template (default) or a regex with named groups."""
    if not source.strip():
        raise PatternError("Pattern is empty.")
    expression = source if regex else template_to_regex(source)
    try:
        compiled = re.compile(expression, re.IGNORECASE)
    except re.error as exc:
        raise PatternError(f"Invalid pattern: {exc}") from exc

    groups = set(compiled.groupindex)
    unknown = groups - FIELDS
    if unknown:
        raise PatternError(_unknown_fields_message(unknown))

    if "episode" in groups:
        if "show" not in groups:
            raise PatternError("Episode patterns need a {show} field.")
        if "title" in groups:
            raise PatternError("Use {show} for series names; {title} is for movies.")
        kind: MediaKind = "episode"
    elif "title" in groups:
        stray = groups & _EPISODE_ONLY
        if stray:
            raise PatternError(
                f"Movie patterns can't use episode fields: {', '.join(sorted(stray))}."
            )
        kind = "movie"
    else:
        raise PatternError(
            "Pattern must describe an episode ({show} and {episode}) or a movie ({title})."
        )

    return Pattern(
        source=source,
        regex=compiled,
        kind=kind,
        is_regex=regex,
        matches_path="/" in source,
    )


def _unknown_fields_message(names: set[str]) -> str:
    return (
        f"Unknown field(s): {', '.join(sorted(names))}. "
        f"Supported fields: {', '.join(sorted(FIELDS))}."
    )
