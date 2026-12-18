"""Work out every rename up front so problems surface before anything changes."""

import os
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path

from reshelf.patterns import MediaKind, Pattern, PatternMatch, compile_pattern
from reshelf.presets import Preset, get_preset

VIDEO_EXTENSIONS = frozenset(
    {
        ".avi",
        ".flv",
        ".m2ts",
        ".m4v",
        ".mkv",
        ".mov",
        ".mp4",
        ".mpeg",
        ".mpg",
        ".ts",
        ".webm",
        ".wmv",
    }
)
COMPANION_EXTENSIONS = frozenset({".ass", ".idx", ".nfo", ".srt", ".ssa", ".sub", ".sup", ".vtt"})

# Without the Windows long-path opt-in, many programs (Explorer, some media servers)
# can't open paths longer than this.
MAX_PATH = 260


@dataclass(frozen=True)
class Operation:
    source: Path
    target: Path
    # The video this subtitle/.nfo belongs to; None for videos themselves.
    companion_of: Path | None = None
    # How the pattern matched this video; None for companions.
    match: PatternMatch | None = None


@dataclass(frozen=True)
class Conflict:
    target: Path
    sources: tuple[Path, ...]
    reason: str


@dataclass
class Plan:
    source_root: Path
    dest_root: Path
    # What produced the plan, recorded in the journal.
    pattern: str = ""
    preset: str = ""
    kind: MediaKind = "episode"
    videos_total: int = 0
    # Video -> the text the pattern was compared against, for every scanned video.
    subjects: dict[Path, str] = field(default_factory=dict)
    operations: list[Operation] = field(default_factory=list)
    unmatched: list[Path] = field(default_factory=list)
    # Files that are already at their target.
    skipped: list[Path] = field(default_factory=list)
    conflicts: list[Conflict] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.conflicts

    @property
    def videos_matched(self) -> int:
        return self.videos_total - len(self.unmatched)


def scan(source_root: Path, *, exclude: Path | None = None) -> list[Path]:
    """All files under source_root, sorted, skipping the exclude folder."""
    files: list[Path] = []
    for dirpath, dirnames, filenames in os.walk(source_root):
        current = Path(dirpath)
        if exclude is not None:
            dirnames[:] = [d for d in dirnames if not _same_path(current / d, exclude)]
        files.extend(current / name for name in filenames)
    return sorted(files)


class SourceFolderError(ValueError):
    pass


def plan_from_spec(
    source_root: Path, dest_root: Path, pattern: str, preset: str, *, regex: bool = False
) -> Plan:
    """Plan from user input: a pattern string and a preset name.

    Raises PatternError, UnknownPresetError, or SourceFolderError for bad input.
    """
    compiled = compile_pattern(pattern, regex=regex)
    target_preset = get_preset(preset)
    if not source_root.is_dir():
        raise SourceFolderError(f"Source folder doesn't exist: {source_root}")
    return build_plan(source_root, dest_root, compiled, target_preset)


def build_plan(source_root: Path, dest_root: Path, pattern: Pattern, preset: Preset) -> Plan:
    source_root = source_root.resolve()
    dest_root = dest_root.resolve()
    plan = Plan(
        source_root=source_root, dest_root=dest_root, pattern=pattern.source, preset=preset.name
    )

    # If the library is being built inside the source folder, don't treat its
    # contents as new input.
    exclude = (
        dest_root if dest_root != source_root and dest_root.is_relative_to(source_root) else None
    )
    files = scan(source_root, exclude=exclude)
    videos = [f for f in files if f.suffix.lower() in VIDEO_EXTENSIONS]
    companions = [f for f in files if f.suffix.lower() in COMPANION_EXTENSIONS]

    plan.kind = pattern.kind
    plan.videos_total = len(videos)
    candidates: list[Operation] = []
    for video in videos:
        relative = video.relative_to(source_root)
        plan.subjects[video] = pattern.subject(relative)
        details = pattern.match_details(relative)
        if details is None:
            plan.unmatched.append(video)
            continue
        target = dest_root / preset.target(details.info, video.suffix)
        candidates.append(Operation(video, target, match=details))

    candidates.extend(_companion_operations(candidates, companions))

    by_target: dict[str, list[Operation]] = defaultdict(list)
    for op in candidates:
        by_target[_key(op.target)].append(op)

    for ops in by_target.values():
        if len(ops) > 1:
            plan.conflicts.append(
                Conflict(
                    target=ops[0].target,
                    sources=tuple(op.source for op in ops),
                    reason="Several files would get the same name.",
                )
            )
            continue
        op = ops[0]
        if op.target.exists():
            if _is_same_file(op.source, op.target):
                plan.skipped.append(op.source)
            else:
                plan.conflicts.append(
                    Conflict(op.target, (op.source,), "A different file already exists here.")
                )
            continue
        if len(str(op.target)) >= MAX_PATH:
            plan.warnings.append(
                f"Path is {len(str(op.target))} characters; many Windows programs can't "
                f"open paths of {MAX_PATH} or more: {op.target}"
            )
        plan.operations.append(op)

    return plan


def _companion_operations(videos: list[Operation], companions: list[Path]) -> list[Operation]:
    """Subtitles and .nfo files named after a video follow it to its new name.

    'Show.S01E01.en.srt' belongs to 'Show.S01E01.mkv' and becomes
    '<new name>.en.srt'. When several videos could claim a file, the one with
    the longest matching name wins.
    """
    by_dir: dict[Path, list[Operation]] = defaultdict(list)
    for op in videos:
        by_dir[op.source.parent].append(op)

    result: list[Operation] = []
    for companion in companions:
        name = companion.name.casefold()
        owners = [
            op
            for op in by_dir.get(companion.parent, [])
            if name.startswith(op.source.stem.casefold() + ".")
        ]
        if not owners:
            continue
        owner = max(owners, key=lambda op: len(op.source.stem))
        rest = companion.name[len(owner.source.stem) :]
        target = owner.target.with_name(owner.target.stem + rest)
        result.append(Operation(companion, target, companion_of=owner.source))
    return result


def _key(path: Path) -> str:
    # Windows and macOS filesystems are case-insensitive by default.
    return str(path).casefold()


def _same_path(a: Path, b: Path) -> bool:
    return _key(a.resolve()) == _key(b.resolve())


def _is_same_file(a: Path, b: Path) -> bool:
    try:
        return a.samefile(b)
    except OSError:
        return False
