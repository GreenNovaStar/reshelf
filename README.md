# reshelf

Rename a media library into the layout Plex, Jellyfin, Emby, or Kodi expects, and undo it if you change your mind.

You describe how your files are named today, with a simple template like `{show}.S{season}E{episode}*` or a regex. reshelf previews every change, then builds the library. By default it uses hardlinks, so your original files stay exactly where they are. Every run is journaled, so you can undo it.

```
Downloads/                                   Library/TV/
  The.Office.S02E05.720p.WEB.mkv       ->      The Office/Season 02/The Office - s02e05.mkv
  The.Office.S02E05.720p.WEB.en.srt    ->      The Office/Season 02/The Office - s02e05.en.srt
  The.Office.S02E06.720p.WEB.mkv       ->      The Office/Season 02/The Office - s02e06.mkv
```

## Features

- **Your naming, your rules.** Templates or regexes describe your current file names; no online lookups, no guessing. Folder names can supply fields too.
- **Presets** for Plex, Jellyfin/Emby, and Kodi, including years, episode titles, multi-episode files, and specials.
- **Preview first.** Every run shows the full old to new list, unmatched files, and conflicts before anything changes.
- **Non-destructive by default.** Hardlink mode builds the library without touching or duplicating the originals (good for files you're still seeding). `copy` and `rename` modes are available too.
- **Undo.** Every change is written to a journal *before* it happens, so any run can be reversed, even one that crashed halfway. Undo never deletes a file it can't prove it made.
- **Subtitles and `.nfo` files follow their video**, keeping language tags like `.en` and `.forced`.
- **Safe names everywhere.** Names are cleaned for Windows, and the tool catches case-insensitive collisions and long paths.
- **Local HTTP API** so a GUI can be built on the same engine.

## Requirements

- Python 3.12+
- [uv](https://docs.astral.sh/uv/) (recommended) or pip

## Installation

reshelf isn't published to a package index. Install it from a clone of this repository:

```bash
git clone https://github.com/GreenNovaStar/reshelf.git
cd reshelf
uv tool install .            # adds the `reshelf` command
uv tool install ".[api]"     # same, plus the HTTP API server
```

With pip: `pip install .` or `pip install ".[api]"`.

Or run it straight from the checkout without installing: `uv sync`, then `uv run reshelf ...`.

## Quick start

**1. Preview.** Nothing changes:

```bash
reshelf preview ~/Downloads --dest ~/Media/TV --pattern "{show}.S{season}E{episode}*"
```

Check the From/To table, the "Didn't match the pattern" list, and any conflicts. Adjust the pattern until it looks right.

**2. Apply.** Shows the same preview and asks before doing anything:

```bash
reshelf apply ~/Downloads --dest ~/Media/TV --pattern "{show}.S{season}E{episode}*"
```

```
Run 1: 3 file(s) done. Undo with: reshelf undo 1
```

Hardlinks need the source and destination on the same drive. Across drives, add `--mode copy`.

**3. Point your media server** at `~/Media/TV`.

**4. Changed your mind?**

```bash
reshelf history      # list runs
reshelf undo         # undo the latest run
reshelf undo 1       # or a specific one
```

### More pattern examples

| Your files look like | Pattern |
|---|---|
| `Lost.S01E02.720p.mkv` | `{show}.S{season}E{episode}*` |
| `[Group] Frieren - 07 [1080p].mkv` | `[*] {show} - {episode} *` |
| `Lost S01E01-E02 - Pilot.mkv` | `{show} S{season}E{episode}-E{episode_end} - {episode_title}` |
| `Severance/Season 2/sev.e03.mkv` | `{show}/Season {season}/*E{episode}*` |
| `Heat (1995) 1080p.mkv` | `{title} ({year})*` |
| `Fargo.2x04.mkv` | `--regex` with `(?P<show>.+?)\.(?P<season>\d+)x(?P<episode>\d+)` |

Choose the output layout with `--preset plex` (default), `jellyfin` (also for Emby), or `kodi`.

## Documentation

| Topic | |
|---|---|
| [Patterns](docs/patterns.md) | Template and regex syntax, every field, matching rules, how text is cleaned |
| [Presets](docs/presets.md) | Exact output layout per media server, companion files, name cleaning, conflicts |
| [Modes, journal, and undo](docs/modes-and-undo.md) | link vs. copy vs. rename, how runs are recorded, what undo will and won't do, crash recovery |
| [CLI reference](docs/cli.md) | Every command, option, and exit code |
| [HTTP API](docs/api.md) | Endpoints, request/response examples, security model |
| [Architecture](docs/architecture.md) | Code layout and data flow, for contributors |

## Configuration

| Setting | Default | Description |
|---|---|---|
| `--journal PATH` / `RESHELF_JOURNAL` | `~/.reshelf/journal.db` | Where runs are recorded for undo. Use the same one for `apply` and `undo`. |

Everything else is set per command; see the [CLI reference](docs/cli.md).

## HTTP API

```bash
reshelf serve        # http://127.0.0.1:8765, interactive docs at /docs
```

Endpoints for presets, preview, apply, runs, and undo. It only accepts local requests and can't be called by websites you visit. See [docs/api.md](docs/api.md).

## Development

```bash
uv sync                # install, including dev and API dependencies
uv build               # build
uv run ruff format .   # format
uv run ruff check .    # lint
uv run pytest          # test
```

See [docs/architecture.md](docs/architecture.md) for how the code is organized.

## License

[MIT](LICENSE)
