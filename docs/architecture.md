# Architecture

This is for anyone changing reshelf's code. User-facing behavior is documented in the other files in this folder.

## Layout

```
src/reshelf/
  patterns.py   pattern text  ->  Pattern  ->  MediaInfo (per file)
  presets.py    MediaInfo  ->  relative target path; Windows-safe names
  planner.py    scan folder, match, add companions, find conflicts  ->  Plan
  journal.py    SQLite: runs, operations, created_dirs
  apply.py      Plan + Journal  ->  filesystem changes (link/copy/rename)
  undo.py       Journal  ->  reverse a run, safely
  cli.py        Typer + Rich front end
  api.py        FastAPI front end (optional "api" extra)
  __main__.py   python -m reshelf
tests/          one test module per source module, plus CLI and API tests
docs/           user documentation
```

## Data flow

```
                 pattern string                 preset name
                       |                             |
              compile_pattern()                get_preset()
                       |                             |
                    Pattern                        Preset
                       \                           /
   source folder ----> build_plan() / plan_from_spec()
                                   |
                                  Plan  (operations, unmatched, skipped, conflicts, warnings)
                                   |
                     apply_plan(plan, journal, mode)  ---->  journal.db
                                   |                             |
                              ApplyResult                undo_run(journal, run_id)
                                                                 |
                                                            UndoResult
```

**The core is the only place with logic.** `cli.py` and `api.py` are thin layers. They turn input into calls to `plan_from_spec`, `apply_plan`, `undo_run`, and `find_run`, and turn the results into terminal output or JSON. Put new behavior in the core so both front ends get it.

## Modules

### patterns.py
- `compile_pattern(source, regex=False) -> Pattern` validates fields and decides `kind` (`"episode"` or `"movie"`). It raises `PatternError` with a user-facing message.
- A template becomes a regex via `template_to_regex`: literals are escaped, `*` becomes `.*?`, and `{field}` becomes a named group using `_FIELD_REGEX`.
- `Pattern.match(relative_path) -> MediaInfo | None`. Templates use `fullmatch` and regexes use `search`. Patterns containing `/` see the relative path; others see only the stem.
- `MediaInfo` is a frozen dataclass and the only thing presets consume.

### presets.py
- `Preset` is data plus two methods: `episode_code(info)` and `target(info, extension) -> PurePosixPath` (relative to the destination).
- To add a preset, add a `Preset(...)` to `PRESETS`. If a layout needs something the fields can't express, extend `Preset` instead of special-casing names.
- `sanitize_component` is applied to every component that comes from user data.

### planner.py
- `scan` walks the source with `os.walk`, sorted, and can skip the destination when it's inside the source.
- `build_plan` matches videos, then attaches companions (`_companion_operations`), then groups by case-folded target to find duplicates, then checks the disk for existing targets.
- `plan_from_spec` is the entry point for raw user input (a pattern string, preset name, and path). Front ends should call it instead of composing the steps themselves.
- `Plan` records `pattern` and `preset` so the journal can describe runs.

### journal.py
- One `sqlite3` connection per `Journal`, in autocommit mode with `synchronous=FULL`. Every write is durable immediately, which the write-ahead design depends on.
- Not thread-safe (sqlite connections can't cross threads). The API opens one per request.
- Schema: `runs`, `operations` (with a `size`/`mtime_ns` fingerprint recorded after each operation), and `created_dirs`. `CREATE TABLE IF NOT EXISTS` runs on open; there are no migrations yet. If you change the schema, add a migration step rather than editing the existing tables in place.

### apply.py
- `apply_plan` stops at the first `OSError` and records it. Each operation:
  1. `add_operation` (pending)
  2. `_make_parents`, which records each folder before `mkdir`
  3. a last-moment existence check
  4. `_perform`
  5. `set_operation_state("done", fingerprint)`
- `copy` writes `<target>.reshelf-partial` and then renames it, so a complete-looking target is always a complete copy.
- `move` is `os.rename`, falling back to `shutil.move` across devices. Undo uses it too.

### undo.py
- `find_run` resolves "latest" and validates the status. `undo_run` reverses operations in reverse order, then removes empty created folders in reverse order.
- Safety checks raise `_Keep(reason)`. The operation is marked `undo_failed`, reported, and retried by the next undo. **Never add a code path that deletes a file without proving reshelf made it.**

### cli.py
- Typer app with Rich output. Every user-derived string printed through Rich must go through `escape()` (file names like `[Group] Show` would otherwise be parsed as markup).
- `main()` sets stdout/stderr to `errors="replace"` so legacy Windows consoles don't crash on file names they can't encode.
- `serve` imports `uvicorn` and `reshelf.api` lazily, so the base install doesn't need them.

### api.py
- `create_app(journal_path, allowed_hosts=None)` is an app factory (tests build their own app).
- Keep the security properties described in [api.md](api.md#security): `TrustedHostMiddleware`, FastAPI's strict JSON content type (the default), and no CORS middleware.

## Testing

- `uv run pytest`. Tests use `tmp_path` for all files and pass an explicit journal path, so they never touch real media or `~/.reshelf`.
- Write test files with `encoding="utf-8"`; Windows defaults to cp1252.
- Filesystem edge cases (interrupted runs, replaced files) are simulated by editing the disk or journal directly; see `tests/test_undo.py`.
- API tests use FastAPI's `TestClient` with `base_url="http://127.0.0.1"`, since other hosts are rejected.

## Commands

| Task | Command |
|---|---|
| Install | `uv sync` |
| Build | `uv build` |
| Format | `uv run ruff format .` |
| Lint | `uv run ruff check .` |
| Test | `uv run pytest` |
