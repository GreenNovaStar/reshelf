# Patterns

A pattern tells reshelf how your files are named **today**, so it can pull out the show, season, episode, title, and so on. reshelf never looks anything up online. Everything comes from your file names (and optionally folder names).

You pass a pattern with `--pattern` / `-p` (CLI) or `"pattern"` (API). There are two syntaxes:

- **Templates** (default): readable placeholders like `{show}.S{season}E{episode}*`.
- **Regex** (`--regex`, or `"regex": true` in the API): Python regular expressions with named groups.

Always run `reshelf preview` first to check that a pattern matches what you expect.

## Fields

| Field | Kind | Matches (in templates) | Notes |
|---|---|---|---|
| `show` | text | anything (as little as possible) | Series name. Required for episodes. |
| `title` | text | anything (as little as possible) | Movie title. Required for movies. |
| `episode_title` | text | anything (as little as possible) | Optional episode name, episodes only. |
| `season` | number | 1–4 digits | Defaults to `1` when the pattern has no season. |
| `episode` | number | 1–4 digits | Required for episodes. |
| `episode_end` | number | 1–4 digits | Last episode of a multi-episode file, e.g. the `02` in `S01E01-E02`. |
| `year` | number | exactly 4 digits | Works for both shows and movies. |

Any other field name is an error, and so is using a field twice.

### Episode patterns vs. movie patterns

reshelf decides what a pattern describes from the fields it uses:

- **Episode pattern**: contains `{episode}`. It must also contain `{show}`, and it can't contain `{title}`.
- **Movie pattern**: contains `{title}` and no `{episode}`. It can't use `show`, `season`, `episode_end`, or `episode_title`.
- Anything else (e.g. only `{year}`) is rejected.

One pattern describes one kind of media. To organize shows and movies, run reshelf once for each, usually with different `--dest` folders.

## Template syntax

| Piece | Meaning |
|---|---|
| `{field}` | Captures a field (see the table above). |
| `*` | Matches anything, including nothing. The text is ignored. |
| anything else | Matched literally. `.`, `(`, `[`, `+` and so on are **not** special. |

Rules:

- **The whole name must match.** A template is compared against the entire file name without its extension. `{show} - {episode}` does not match `Show - 07 extra.mkv`; use `{show} - {episode}*` to allow trailing text.
- **Case doesn't matter.** `S{season}E{episode}` matches `s01e02` and `S01E02`.
- **Text fields take as little as possible.** The literal text after a field decides where it ends. In `{show}.S{season}E{episode}*`, `show` stops at the first `.S` followed by digits.

### Examples

| Your file | Template | Result |
|---|---|---|
| `Lost.S01E02.720p.mkv` | `{show}.S{season}E{episode}*` | show `Lost`, season 1, episode 2 |
| `The.Office.S02E05.WEB.mkv` | `{show}.S{season}E{episode}*` | show `The Office`, season 2, episode 5 |
| `[Group] Frieren - 07 [1080p].mkv` | `[*] {show} - {episode} *` | show `Frieren`, season 1, episode 7 |
| `Lost S01E01-E02.mkv` | `{show} S{season}E{episode}-E{episode_end}` | episodes 1–2 |
| `Lost S01E01 - Pilot.mkv` | `{show} S{season}E{episode} - {episode_title}` | episode title `Pilot` |
| `Fargo 2x04.mkv` | `{show} {season}x{episode}` | season 2, episode 4 |
| `Heat (1995).mkv` | `{title} ({year})` | movie `Heat`, 1995 |
| `Heat (1995) 1080p BluRay.mkv` | `{title} ({year})*` | movie `Heat`, 1995 |
| `Blade.Runner.1982.mkv` | `{title}.{year}` | movie `Blade Runner`, 1982 |

## Using folder names

If a pattern contains `/`, it's matched against the file's path **relative to the source folder** (still without the extension), using `/` as the separator on every OS. This lets folder names supply fields:

```
Downloads/
  Severance/
    Season 2/
      sev.e03.mkv
```

```bash
reshelf preview Downloads -d Library -p "{show}/Season {season}/*E{episode}*"
```

That gives show `Severance`, season 2, episode 3.

Patterns without `/` only look at the file name, and the folder it's in doesn't matter. reshelf always scans the source folder recursively either way.

## How extracted text is cleaned

Text fields (`show`, `title`, `episode_title`) are tidied up:

1. Underscores become spaces: `Breaking_Bad` becomes `Breaking Bad`.
2. Dots become spaces **only if the value has no spaces already**. So `The.Office` becomes `The Office`, but `Mr. Robot` stays `Mr. Robot`.
3. Repeated whitespace collapses to one space; leading/trailing spaces and dashes are stripped.

Number fields are converted to integers, so `S01E002` gives season 1, episode 2. Leading zeros are re-added by the [preset](presets.md).

## Regex syntax

For anything a template can't express, pass `--regex` and write a Python regular expression with [named groups](https://docs.python.org/3/library/re.html#index-17) using the field names above:

```bash
reshelf preview Downloads -d Library --regex -p "(?P<show>.+?)\.(?P<season>\d+)x(?P<episode>\d+)"
```

Differences from templates:

- **Regexes search, they don't have to match the whole name.** Add `^` and `$` if you want to anchor them.
- Matching is still case-insensitive, and still compares against the name without its extension (or the relative path, if the regex contains `/`).
- Optional groups that don't participate in a match are simply missing. For example, `(?P<title>[^(]+?)(?: \((?P<year>\d{4})\))?$` matches both `Heat (1995)` and `Heat`.
- If an episode match has no `show` or `episode` value (or a movie match has no `title`), the file counts as unmatched.
- Number fields (`season`, `episode`, `episode_end`, `year`) must capture digits. An empty capture counts as missing, so `S(?P<season>\d*)E` on `Show.SE03` gives season 1. A capture with anything else in it (`Sxx`) makes the file unmatched.

Quote regexes in your shell: single quotes in bash/zsh, single or double quotes in PowerShell.

## Which files are considered

- **Videos**: `.avi .flv .m2ts .m4v .mkv .mov .mp4 .mpeg .mpg .ts .webm .wmv`. These are matched against the pattern. Videos that don't match are listed as *unmatched* in the preview.
- **Companions**: `.ass .idx .nfo .srt .ssa .sub .sup .vtt`. These aren't matched against the pattern; they follow a video instead (see [Companion files](presets.md#companion-files)).
- **Everything else** (images, `.txt`, samples in other formats) is ignored and never touched.
