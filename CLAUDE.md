# reshelf

Python CLI that renames media libraries into Plex / Jellyfin / Kodi layouts from user-defined filename patterns, with undo.

## Architecture
- `src/reshelf/`: the core engine (pattern parsing, target presets, planning, applying, journal/undo) as plain, typed functions with no CLI or I/O-presentation code. A future HTTP API for a GUI will call the same core.
- `src/reshelf/cli.py`: thin Typer + Rich layer over the core. No business logic here.
- `tests/`: pytest. Filesystem tests use `tmp_path`; never touch real media.

## Design rules
- Plan before acting: compute the full list of old → new paths, detect collisions, and show a preview before changing anything.
- Write the journal entry *before* each filesystem change, so a crash midway is still undoable.
- Default mode is hardlinks (originals untouched); in-place rename is opt-in.
- Must handle Windows: illegal filename characters, long paths, case-insensitive collisions.

## Commands
- Install: `uv sync`
- Build: `uv build`
- Format: `uv run ruff format .`
- Lint: `uv run ruff check .`
- Test: `uv run pytest`
- Run: `uv run reshelf --help`
