# reshelf

Rename a media library into the layout Plex, Jellyfin, Emby, or Kodi expects, and undo it if you change your mind.

You describe how your files are named today (a simple template or a regex with named groups). reshelf previews the result, then builds the target layout. The default is hardlinks, so your originals stay untouched. Every run is written to a journal so it can be undone.

> Status: in development.

## Usage

Preview what would happen (nothing is changed):

```bash
reshelf preview ~/Downloads/Shows --dest ~/Media/TV --pattern "{show}.S{season}E{episode}*" --preset plex
```

```
From                           To
The.Office.S01E01.720p.mkv     The Office/Season 01/The Office - s01e01.mkv
The.Office.S01E01.720p.en.srt  The Office/Season 01/The Office - s01e01.en.srt
```

Build the library (shows the same preview, then asks for confirmation):

```bash
reshelf apply ~/Downloads/Shows --dest ~/Media/TV --pattern "{show}.S{season}E{episode}*"
```

| `--mode` | What happens |
|---|---|
| `link` (default) | Hardlinks: the library points at the same data, originals stay where they are, no extra disk space. Source and destination must be on the same drive. |
| `copy` | Full copies. Works across drives, uses double the space. |
| `rename` | Moves the original files into the library. |

Every run is recorded in a journal (`~/.reshelf/journal.db`; override with `--journal` or `RESHELF_JOURNAL`) before any file is touched. Runs with conflicts (two files that would get the same name, or a target that already exists) are refused.

### Undo

```bash
reshelf history     # list runs
reshelf undo        # undo the latest run (asks first)
reshelf undo 3      # undo a specific run
```

Undo removes the links or copies a run made (or moves renamed files back) and deletes folders the run created if they're now empty. It also works on runs that stopped partway because of an error or a crash.

Undo never deletes something it can't prove it made. If a library file was replaced or edited since the run, or the original is gone so the library file is the only copy, it's kept and reported. Fix those and run the same `undo` again to retry them.

`reshelf presets` lists the target layouts (`plex`, `jellyfin` for Jellyfin and Emby, `kodi`).

### Patterns

A pattern describes how your files are named **now**. It must match the whole file name, without the extension.

| Syntax | Meaning |
|---|---|
| `{show}`, `{title}`, `{episode_title}` | Text fields. Dots and underscores become spaces. |
| `{season}`, `{episode}`, `{episode_end}` | Numbers. Season defaults to 1. |
| `{year}` | Four-digit year. |
| `*` | Anything (ignored). |

Episodes need `{show}` and `{episode}`; movies need `{title}`. Matching is case-insensitive. A pattern that contains `/` matches the path below the source folder, so folder names can supply fields: `{show}/Season {season}/*E{episode}*`.

Examples:

- `{show}.S{season}E{episode}*` matches `Lost.S01E02.720p.mkv`
- `[*] {show} - {episode} *` matches `[Group] Frieren - 07 [1080p].mkv`
- `{show} S{season}E{episode}-E{episode_end}` matches `Lost S01E01-E02.mkv`
- `{title} ({year})*` matches `Heat (1995) 1080p.mkv`

For anything trickier, pass `--regex` and use Python named groups: `(?P<show>.+?)\.(?P<season>\d+)x(?P<episode>\d+)`.

Subtitles (`.srt`, `.ass`, ...) and `.nfo` files named after a video move with it, keeping language tags like `.en`.

## Planned features
- User-defined patterns: templates like `{show}.S{season}E{episode}` or regex with named groups
- Output presets for Plex, Jellyfin/Emby, and Kodi
- Dry-run preview of old → new names, with unmatched files flagged
- Hardlink mode (default) or in-place rename
- Undo any run from a SQLite journal
- Core engine usable as a library, so a GUI can be added on top via a local HTTP API

## Setup
Requires [uv](https://docs.astral.sh/uv/).

```bash
uv sync
uv run reshelf --help
```

## Development
```bash
uv build            # build
uv run ruff format . # format
uv run ruff check .  # lint
uv run pytest        # test
```
