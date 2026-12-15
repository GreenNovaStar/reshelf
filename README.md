# reshelf

Rename a media library into the layout Plex, Jellyfin, Emby, or Kodi expects, and undo it if you change your mind.

You describe how your files are named today (a simple template or a regex with named groups). reshelf previews the result, then builds the target layout. The default is hardlinks, so your originals stay untouched. Every run is written to a journal so it can be undone.

> Status: early scaffold. Only `reshelf version` works so far.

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
