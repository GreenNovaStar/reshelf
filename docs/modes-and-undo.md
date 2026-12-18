# Modes, the journal, and undo

## Modes

`reshelf apply --mode` (API: `"mode"`) decides how the library is built.

| Mode | What it does | Originals | Disk space | Limits |
|---|---|---|---|---|
| `link` (default) | Creates a **hardlink** at each target | Untouched, still in place | None extra | Source and destination must be on the **same drive/volume**, on a filesystem with hardlinks (NTFS, ext4, APFS, btrfs, ZFS, ...; **not** FAT32/exFAT) |
| `copy` | Copies each file (keeping timestamps) | Untouched | Doubles | None |
| `rename` | **Moves** each file to its target | Moved into the library | None extra | Across drives it copies, then deletes the original |

### Why hardlinks are the default

A hardlink is a second name for the same data on disk. The library entry and the original are the same file: same contents, no extra space. Delete either name and the other still works.

So with `link` mode:

- Your downloads folder stays exactly as it was, which matters if you're still seeding torrents.
- The media server sees a perfectly named library.
- Undo only has to remove the extra names.

Note that because both names point at the same data, **editing** the file through either name changes both. Media servers only read files, so this rarely matters.

If source and destination are on different drives, `link` fails on the first file with:

```
Run 2 stopped after 0 file(s): ... (hardlinks only work within one drive; use --mode copy)
```

Use `--mode copy`, or put the library on the same drive.

### `copy` details

Each file is copied to a temporary name (`<target>.reshelf-partial`) and only renamed to its final name once the copy is complete. A half-finished copy therefore never looks like a real library file, and undo cleans up any leftover partial file.

### `rename` details

Files are moved into the library. Folders left empty in the source are **not** deleted. Undo moves the files back to their exact original paths, recreating source folders if needed.

## The journal

Every `apply` is recorded as a **run** in a SQLite database:

- Default location: `~/.reshelf/journal.db` (on Windows, `C:\Users\<you>\.reshelf\journal.db`).
- Override with `--journal <path>` or the `RESHELF_JOURNAL` environment variable. This works for `apply`, `undo`, `history`, `serve`, and `gui`. Use the same journal for undo that you used for apply.

For each run, the journal stores the mode, source and destination folders, preset, pattern, and status. It also stores every operation (source path, target path, state) and every folder the run created.

**Write-ahead order.** For each file, reshelf:

1. records the operation as `pending` (and records any folders it's about to create),
2. performs the filesystem change,
3. marks the operation `done`, along with the new file's size and modification time.

Each step is committed to disk immediately. If reshelf crashes, the power goes out, or you press Ctrl+C partway through, the journal still knows about every change that might have happened, and undo can reverse them.

**Stops on the first error.** If an operation fails (a permission error, disk full, a target that appeared after the preview), the run stops there. That operation is marked `failed`, the run is marked `failed`, and `apply` exits with code 1. Everything done so far stays recorded and can be undone.

### Run statuses

| Status | Meaning |
|---|---|
| `applying` | In progress, or the process died midway |
| `applied` | Every operation succeeded |
| `failed` | Stopped at an error; earlier operations are done |
| `undone` | Fully reversed |
| `partially undone` | Undo ran, but some files were kept (see below); you can run it again |

`reshelf history` shows all runs, newest first.

## Undo

```bash
reshelf undo        # the most recent run that can be undone
reshelf undo 3      # a specific run
reshelf undo 3 -y   # without the confirmation prompt
```

Undo goes through the run's operations **in reverse order**:

- **link / copy**: deletes the file the run created at each target.
- **rename**: moves each file from its target back to its original path.

Then it removes the folders the run created, but only if they're now empty, so anything else you've put in them (posters, other episodes) stays. Folders that existed before the run are never removed.

Runs that are `applying` (crashed), `failed`, or `partially undone` can all be undone. A run that's already `undone` can't be undone again.

### What undo refuses to delete

Undo only deletes a file when it can prove reshelf made it and that deleting it loses nothing. It **keeps** a file and reports it when:

| Situation | Mode | Why it's kept |
|---|---|---|
| The original is gone | link, copy | The library file is now the only copy of your data |
| The target is no longer a hardlink to the original | link | Something replaced it after the run |
| The target's size or modification time changed | copy | It was edited after the run |
| An interrupted copy's target doesn't match the original | copy | reshelf can't confirm it made that file |
| Something now exists at the original path | rename | Moving back would overwrite it |
| The renamed file is missing | rename | Nothing to move back |

In `rename` mode, edits made after the run don't block undo, because moving a file back never loses data.

Kept files are listed and `undo` exits with code 1:

```
Undid 2 file(s) from run 4.
Kept 1 file(s):
  C:\Media\TV\Lost\Season 01\Lost - s01e01.mkv: the original is gone, so this is the only copy; kept it
Fix these and run the same undo again to retry them.
```

The run becomes `partially undone`. Sort out the listed files (move them back by hand, or delete them if you're sure) and run the same `reshelf undo <id>` again. It retries only the operations that are left.

### Crash recovery

Operations still marked `pending` when undo runs are handled by checking what's actually on disk:

- **link**: if the target exists and is a hardlink to the original, it's removed.
- **copy**: any `.reshelf-partial` file is removed. A finished target is removed only if its size and modification time match the original.
- **rename**: if the file is at the target and not at the original path, it's moved back. If it's still at the original path, the move never happened and nothing needs doing.
