# GUI

reshelf has a web GUI that runs locally in your browser. It does everything the CLI does (preview, apply, undo, history) on the same engine and the same journal. A run you start in the GUI can be undone from the CLI, and the other way round.

## Starting it

The GUI is served by reshelf's local server, which needs the `api` extra (see [installation](../README.md#installation), e.g. `uv tool install "reshelf[api] @ git+https://github.com/GreenNovaStar/reshelf"`).

```bash
reshelf gui
```

This starts the server on `http://127.0.0.1:8765/` and opens it in your default browser. Keep the terminal open while you use it; press Ctrl+C there to stop.

| Option | Description |
|---|---|
| `--port 9000` | Use another port. `0` picks a free one. |
| `--no-browser` | Don't open the browser; just print the address. |
| `--journal PATH` | Use a different journal (also `RESHELF_JOURNAL`). |

`reshelf serve` serves the same GUI at `/` without opening a browser. See the [CLI reference](cli.md#gui).

The GUI remembers your folders, layout, mode, and pattern in the browser between visits. Browsers keep this per address, so use the same port to keep it.

## New run

![The New run screen](images/gui-new-run.png)

Everything is on one page, and the preview updates as you type.

### 1. Folders & layout

- **Your files (source)**: the folder with your current files. It's scanned recursively.
- **Library (destination)**: where the organized library goes. Point your media server here.
- **Media server**: Plex, Jellyfin / Emby, or Kodi. The line underneath shows the layout it produces. See [presets](presets.md).
- **Mode**: Link (hardlinks; the default), Copy, or Rename. See [modes](modes-and-undo.md#modes).

You can paste a path, or use **Browse…**:

![The folder picker](images/gui-folder-picker.png)

The picker lists folders only (never file contents). **Computer** shows all drives, **Home** jumps to your home folder, and **Up** goes to the parent. Click a folder to open it, then **Select this folder**. It's built into reshelf because browsers don't tell web pages the real path of a folder chosen in the system's file dialog.

### 2. How are your files named now?

Type a [pattern](patterns.md) describing your current file names. As you type:

- **Fields are colored** in the box: show in blue, season in amber, episode in green, titles in pink, year in purple, `*` in grey. Unknown field names are red.
- **Field chips** below the box insert a field at the cursor. In Regex mode they insert a named group instead (e.g. `(?P<episode>\d+)`).
- **Template / Regex** switches between the two [syntaxes](patterns.md#regex-syntax).
- **The status line** shows whether it's an episode or movie pattern and how many videos it matches ("Matches 5 of 6 videos"), or the error if the pattern is invalid.
- **? Pattern help** opens a quick reference of fields and examples.

### 3. Preview

The preview refreshes a moment after you stop typing. It's computed by the server from what's actually on disk, so it's exactly what applying would do.

| Tab | Shows |
|---|---|
| **Changes** | Every file that would be created or moved. The parts of each current name that the pattern captured are highlighted in the field's color, which is the quickest way to see whether a pattern is right. Subtitles and `.nfo` files are indented under their video. Switch to **Folder tree** to see the library as it will look. |
| **Unmatched** | Videos the pattern didn't match (they'll be left alone), with the exact text the pattern was compared against. |
| **Conflicts** | Targets two files would share, or that already exist. Any conflict blocks applying. |
| **Already in place** | Files that are already at their target, e.g. from an earlier run. |

Very long lists show the first 500 rows.

### Applying

The button at the bottom names the action: **Link 7 files**, **Copy 7 files**, or **Move 7 files**. It's disabled, with the reason shown next to it, when there are conflicts or nothing to do.

Clicking it asks for confirmation (with both folders and what the mode does), then applies. The result appears in the bar:

- **Run 4: 7 files linked.** Use **Undo** to reverse it straight away, or **View in History**.
- If something failed partway (a permission error, for example), it says where it stopped and offers **Undo what was done**.

After applying, the preview refreshes. Files that were just linked show up under **Already in place**.

## History

![The History screen](images/gui-history.png)

Every run, newest first, with its time, mode, number of files, folders, and a status:

| Status | Meaning |
|---|---|
| applied | Every file succeeded |
| stopped early | Stopped at an error; earlier files are done |
| interrupted | reshelf was closed or crashed mid-run |
| partially undone | Undo ran, but kept some files for safety |
| undone | Fully reversed |

Select a run to see its settings and every file's status. **Undo** (or **Retry undo**) reverses it after a confirmation. Undo never deletes anything it can't prove reshelf made. When it keeps a file, the reason is shown next to it, for example "kept: the original is gone, so this is the only copy". Sort those files out (move them back or delete them yourself), then **Retry undo**. See [what undo refuses to delete](modes-and-undo.md#what-undo-refuses-to-delete).

Each run has its own address (`#/history/3`), so the links from New run open it directly.

## Troubleshooting

| Problem | Fix |
|---|---|
| `Port 8765 is already in use` | reshelf may already be running: open `http://127.0.0.1:8765/`. Otherwise use `--port`. |
| The sidebar says "Not connected to reshelf" | The server isn't running (or was stopped). Start `reshelf gui` again and reload. |
| The page says the GUI hasn't been built | You're running from a checkout whose `src/reshelf/web/` is missing. Run `npm install && npm run build` in `web/`. |
| `The API needs extra packages` | Install with the `api` extra. |
| Folders show up empty in the picker | Hidden and system folders (and ones starting with `.`) are left out. Paste the path instead. |

## Security

The GUI and API only listen on `127.0.0.1` and refuse requests from other websites. See [API security](api.md#security) for the details, including what changes if you run `reshelf serve --host` with a non-local address.
