# reshelf

Python CLI that renames media libraries into Plex / Jellyfin / Kodi layouts from user-defined filename patterns, with undo.

## Architecture
- Core engine: plain, typed functions, with no CLI or HTTP code.
  - `patterns.py`: templates or regexes become `Pattern`, which produces `MediaInfo`
  - `presets.py`: `MediaInfo` becomes a target path (plex/jellyfin/kodi), plus Windows-safe sanitizing
  - `planner.py`: scan, companions, conflicts. `build_plan` is the main entry; `plan_from_spec` takes raw user input
  - `journal.py`: SQLite runs, operations, created_dirs
  - `apply.py`: carry out a plan (link/copy/rename), write-ahead journaling
  - `undo.py`: reverse a run; never deletes what it can't prove it made
- `cli.py`: thin Typer + Rich layer. `api.py`: thin FastAPI layer (optional `api` extra; imported lazily by `reshelf serve`). No business logic in either; both go through `plan_from_spec`, `apply_plan`, `undo_run`.
- `web/`: React + TypeScript + Vite GUI. It calls the API through `web/src/api.ts`, which mirrors docs/api.md, and uses hash routing. It builds into `src/reshelf/web/`, which `api.py` serves at `/`.
- `tests/`: pytest. Filesystem tests use `tmp_path`; never touch real media.
- `docs/`: user docs (patterns, presets, modes-and-undo, cli, api) and `architecture.md` for contributors. The README is an overview that links to them. When behavior, a flag, an endpoint, or an exit code changes, update the matching doc in the same commit.

## Design rules
- Plan before acting: compute the full list of old → new paths, detect collisions, and show a preview before changing anything.
- Write the journal entry *before* each filesystem change, so a crash midway is still undoable.
- Default mode is hardlinks (originals untouched); in-place rename is opt-in.
- Must handle Windows: illegal filename characters, long paths, case-insensitive collisions.
- Escape file names before printing with Rich (`rich.markup.escape`); names like `[Group] Show` are common.
- The API changes files: keep TrustedHostMiddleware (localhost only), strict JSON content type, and no CORS.
- Tests write files with `encoding="utf-8"` (the Windows default is cp1252) and pass `--journal`/`tmp_path` so they never touch `~/.reshelf`.

## Commands
- Install: `uv sync`
- Build: `uv build`
- Format: `uv run ruff format .`
- Lint: `uv run ruff check .`
- Test: `uv run pytest`
- Run: `uv run reshelf --help`
- GUI (`web/`, run from that folder): `npm install`, `npm run build` (type-check and build into `src/reshelf/web/`), `npm run format`, `npm run lint`, `npm test`. Use `npm run format:check` to check formatting without changing files.
- Keep oxlint at zero warnings, and keep `web/src/api.ts` in sync with `api.py` and docs/api.md. When adding an API route, also add it to `API_ROUTES` in `web/vite.config.ts` (the dev proxy).
- User docs for the GUI are in docs/gui.md. Its screenshots (docs/images/) use sample data, never real paths.
- CI (`.github/workflows/ci.yml`) runs the Python checks on Linux, macOS, and Windows, and fails if the committed GUI build is stale.
- Add user-visible changes to `## [Unreleased]` in CHANGELOG.md. Releases are GitHub releases built from `v*` tags (reshelf isn't on PyPI; install docs use the git URL); see docs/releasing.md. The version lives in both pyproject.toml and `src/reshelf/__init__.py`.
- The built GUI in `src/reshelf/web/` is committed. After changing anything in `web/`, run `npm run build` and commit the rebuilt files with the change.
