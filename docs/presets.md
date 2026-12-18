# Presets (target layouts)

A preset decides the folder and file names reshelf creates inside `--dest`. Choose one with `--preset` (default `plex`). `reshelf presets` lists them.

| Preset | For |
|---|---|
| `plex` | Plex |
| `jellyfin` | Jellyfin and Emby (they use the same naming rules) |
| `kodi` | Kodi |

Point your media server's library at the `--dest` folder. Use one destination for shows and a separate one for movies, since media servers expect a separate library for each.

## Episodes

All three presets use `Show/Season NN/<file>`. Only the file name differs.

| | Plex | Jellyfin / Emby | Kodi |
|---|---|---|---|
| Basic | `Lost - s01e01.mkv` | `Lost S01E01.mkv` | `Lost S01E01.mkv` |
| With year | `Lost (2004) - s01e01.mkv` | `Lost (2004) S01E01.mkv` | `Lost (2004) S01E01.mkv` |
| Episode title | `Lost - s01e01 - Pilot.mkv` | `Lost S01E01 - Pilot.mkv` | `Lost S01E01 - Pilot.mkv` |
| Multi-episode | `Lost - s01e01-e02.mkv` | `Lost S01E01-E02.mkv` | `Lost S01E01E02.mkv` |

Full example (Plex, with year and episode title):

```
Lost (2004)/
  Season 01/
    Lost (2004) - s01e01 - Pilot.mkv
```

Details:

- **Folders**: `Show` (or `Show (Year)` when the pattern captured a year), then `Season NN`.
- **Numbers** are padded to at least two digits: `Season 01`, `e07`. Longer numbers are kept whole: `e101`.
- **Season 0** becomes `Season 00`, which all three servers treat as Specials.
- **No season in the pattern** means season 1.
- **Multi-episode ranges** are only written when `episode_end` is greater than `episode`. Otherwise just the first episode is used.
- The video's **extension** is kept but lowercased: `.MKV` becomes `.mkv`. Subtitle and `.nfo` endings are kept as they are (see [companion files](#companion-files)).

## Movies

All presets use the same layout:

```
Heat (1995)/
  Heat (1995).mkv
```

Without a year, it's `Heat/Heat.mkv`. Media servers match movies much more reliably with a year, so capture one with `{year}` if your file names have it.

## Making names valid everywhere

Every folder and file name is cleaned so it works on Windows, which has the strictest rules, and therefore everywhere else too:

| Problem | What happens | Example |
|---|---|---|
| Colon | Replaced with ` - ` | `Star Wars: A New Hope` becomes `Star Wars - A New Hope` |
| `< > " / \ \| ? *` and control characters | Removed | `What If?` becomes `What If` |
| Repeated spaces | Collapsed | |
| Trailing dots or spaces | Removed (Windows can't open these) | `Trailing...` becomes `Trailing` |
| Reserved device names (`CON`, `PRN`, `AUX`, `NUL`, `COM1`–`COM9`, `LPT1`–`LPT9`) | Prefixed with `_` | `CON` becomes `_CON` |
| Nothing left after cleaning | Becomes `_` | `???` becomes `_` |

## Companion files

Subtitle and `.nfo` files follow their video if they're in the **same folder** and their name starts with the video's name (without its extension) followed by a dot. Whatever comes after is kept, so language and flag tags survive:

| Original | Becomes (Plex) |
|---|---|
| `Lost.S01E01.720p.mkv` | `Lost - s01e01.mkv` |
| `Lost.S01E01.720p.srt` | `Lost - s01e01.srt` |
| `Lost.S01E01.720p.en.srt` | `Lost - s01e01.en.srt` |
| `Lost.S01E01.720p.en.forced.srt` | `Lost - s01e01.en.forced.srt` |
| `Lost.S01E01.720p.nfo` | `Lost - s01e01.nfo` |

The comparison ignores case. If several videos could claim a file (e.g. `Show.S01E01.mkv` and `Show.S01E01.Extended.mkv` both claim `Show.S01E01.Extended.srt`), the video with the longest matching name wins. Companion files that don't belong to any matched video are left alone.

Companion extensions: `.ass .idx .nfo .srt .ssa .sub .sup .vtt`.

## Conflicts, skips, and warnings

Before anything changes, reshelf checks the whole plan:

- **Conflict: several files would get the same name.** For example, two copies of the same episode in different folders. The comparison ignores case, because Windows and macOS do. `preview` lists them and `apply` refuses to run until you remove or move the extras.
- **Conflict: a different file already exists at the target.** reshelf never overwrites anything.
- **Skipped: already in place.** The target already exists and is the *same file* (for example a hardlink made by an earlier run, or a file that's already correctly named in `rename` mode). It's counted as "already in place" and left alone, so applying the same command twice is safe.
- **Warning: long path.** Targets of 260 characters or more get a warning, because many Windows programs can't open them. This doesn't block the run.

If `--dest` is inside the source folder (e.g. `reshelf apply Downloads -d Downloads/Plex`), the destination folder is excluded from the scan, so the library isn't fed back into itself.
