# CLI reference

```
reshelf [COMMAND] [OPTIONS]
```

Run `reshelf <command> --help` for the same information in your terminal.

| Command | Purpose |
|---|---|
| [`preview`](#preview) | Show what would be renamed, without changing anything |
| [`apply`](#apply) | Build the library (journaled, undoable) |
| [`undo`](#undo) | Reverse a run |
| [`history`](#history) | List past runs |
| [`presets`](#presets) | List target layouts |
| [`gui`](#gui) | Open the GUI in your browser |
| [`serve`](#serve) | Run the local HTTP API and GUI |
| [`version`](#version) | Show the version |

## Shared options

These options mean the same thing on every command that accepts them.

| Option | Commands | Description |
|---|---|---|
| `SOURCE` (argument) | preview, apply | Folder with your current files. Must exist. Scanned recursively. |
| `--dest`, `-d PATH` | preview, apply | **Required.** Folder where the organized library goes. Created if needed. |
| `--pattern`, `-p TEXT` | preview, apply | **Required.** How your files are named now. See [patterns](patterns.md). |
| `--regex` | preview, apply | Treat `--pattern` as a regex with named groups. |
| `--preset TEXT` | preview, apply | Target layout: `plex` (default), `jellyfin`, `kodi`. See [presets](presets.md). Case-insensitive. |
| `--journal PATH` | apply, undo, history, gui, serve | Journal database. Default `~/.reshelf/journal.db`. Also read from `RESHELF_JOURNAL`. |
| `--yes`, `-y` | apply, undo | Skip the confirmation prompt. |

## preview

```bash
reshelf preview SOURCE --dest DEST --pattern PATTERN [--regex] [--preset NAME]
```

Plans the run and prints it. Nothing on disk changes, and the journal isn't touched.

```
$ reshelf preview Downloads --dest Library/TV --pattern "{show}.S{season}E{episode}*"
            C:\Media\Downloads  ->
              C:\Media\Library\TV
+-------------------------------------------------------------------------------------+
| From                              | To                                              |
|-----------------------------------+-------------------------------------------------|
| The.Office.S02E05.720p.WEB.mkv    | The Office/Season 02/The Office - s02e05.mkv    |
| The.Office.S02E06.720p.WEB.mkv    | The Office/Season 02/The Office - s02e06.mkv    |
| The.Office.S02E05.720p.WEB.en.srt | The Office/Season 02/The Office - s02e05.en.srt |
+-------------------------------------------------------------------------------------+

Didn't match the pattern (1):
  holiday-2019.mp4

3 to rename, 0 already in place, 1 unmatched, 0 conflicts.
```

The output has these sections:

- **From / To table**: every planned operation. Companion files (subtitles, `.nfo`) are shown dimmed.
- **Conflicts**: targets that would collide or already exist, with the source files involved.
- **Didn't match the pattern**: videos the pattern didn't match. These are left alone.
- **Warnings**: e.g. paths of 260 characters or more.
- **Summary line**.

| Exit code | Meaning |
|---|---|
| 0 | Plan is valid (it may still have unmatched files) |
| 1 | Plan has conflicts |
| 2 | Bad input: invalid pattern, unknown preset, or missing source folder |

## apply

```bash
reshelf apply SOURCE --dest DEST --pattern PATTERN [--regex] [--preset NAME]
              [--mode link|copy|rename] [--yes] [--journal PATH]
```

Prints the same preview, asks `Apply N change(s) using <mode>?`, then carries out the plan and records it in the journal.

| Option | Description |
|---|---|
| `--mode`, `-m` | `link` (default): hardlinks, originals untouched, same drive only. `copy`: full copies. `rename`: move the originals. See [modes](modes-and-undo.md#modes). |

```
Run 1: 3 file(s) done. Undo with: reshelf undo 1
```

Behavior:

- A plan with **conflicts is refused** before anything happens.
- If there's nothing to do (everything is already in place, or nothing matched), it prints `Nothing to do.` and exits 0 without creating a run.
- On an error partway through, it stops, prints what failed, and tells you how to undo what was done.
- Running the same `apply` again is safe: files already in place are skipped.

| Exit code | Meaning |
|---|---|
| 0 | Done, or nothing to do |
| 1 | Conflicts, you declined the prompt, or an operation failed |
| 2 | Bad input (pattern, preset, mode, missing source folder) |

## undo

```bash
reshelf undo [RUN_ID] [--yes] [--journal PATH]
```

Reverses a run. Without `RUN_ID`, it picks the most recent run that isn't already undone. It shows the run and asks `Undo run N?` before doing anything.

```
Run 1 (2026-12-15T04:49:27+00:00, link, 3 file(s)): C:\Media\Downloads -> C:\Media\Library\TV
Undid 3 file(s) from run 1.
```

Files that can't safely be removed or moved back are kept and listed. See [what undo refuses to delete](modes-and-undo.md#what-undo-refuses-to-delete). Running the same undo again retries them.

| Exit code | Meaning |
|---|---|
| 0 | Fully undone |
| 1 | Some files were kept, the run doesn't exist or is already undone, there's no journal, or you declined the prompt |

## history

```bash
reshelf history [--journal PATH]
```

Lists runs, newest first: run number, local time, mode, number of files, status, and source and destination folders. Prints `No runs yet.` when the journal is empty or doesn't exist.

## presets

```bash
reshelf presets
```

Lists the available presets with an example of each layout.

## gui

```bash
reshelf gui [--port PORT] [--no-browser] [--journal PATH]
```

Starts the server on `127.0.0.1` and opens the GUI in your default browser. Needs the `api` extra (`uv tool install "reshelf[api] @ git+https://github.com/GreenNovaStar/reshelf"`; see [installation](../README.md#installation)).

| Option | Default | Description |
|---|---|---|
| `--port` | `8765` | Port to listen on. `0` picks a free one. Keep the same port to keep the GUI's remembered settings, which browsers store per address. |
| `--browser` / `--no-browser` | browser | Whether to open the browser automatically. The URL is printed either way. |

If the port is busy, it exits with code 1 and suggests opening the existing address (reshelf may already be running) or choosing another port. Stop it with Ctrl+C.

## serve

```bash
reshelf serve [--host ADDRESS] [--port PORT] [--allow-host NAME]... [--journal PATH]
```

Starts the [HTTP API](api.md), and serves the GUI at `/`. Use this instead of `gui` when you don't want a browser opened, or want to choose the address. Needs the `api` extra (`uv tool install "reshelf[api] @ git+https://github.com/GreenNovaStar/reshelf"`; see [installation](../README.md#installation)).

| Option | Default | Description |
|---|---|---|
| `--host` | `127.0.0.1` | Address to listen on. Anything other than a loopback address (`127.0.0.1`, `::1`, `localhost`) exposes the API to your network **without authentication**, and reshelf prints a warning listing the host names it accepts. |
| `--port` | `8765` | Port to listen on. `0` picks a free port (shown in the startup log). |
| `--allow-host` | none | Another name or address clients may use in the URL, e.g. `nas.lan` or a reverse proxy's name: just the name, without a port. Wildcards like `*` are refused, since they would let any website reach the API through DNS rebinding. Repeat it for several. The local names, the `--host` address, and (for `0.0.0.0`/`::`) this machine's own name and addresses are always accepted. |

Stop it with Ctrl+C.

## version

```bash
reshelf version
```

## Environment variables

| Variable | Used by | Description |
|---|---|---|
| `RESHELF_JOURNAL` | apply, undo, history, gui, serve | Journal database path; `--journal` takes precedence |

## Console output on Windows

On consoles that can't display some characters (the legacy Windows console uses code page 1252), file names containing them are printed with `?` in their place. Only the display is affected; the files are named correctly. Windows Terminal shows them properly.
