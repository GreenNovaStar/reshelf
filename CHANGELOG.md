# Changelog

All notable changes to reshelf are listed here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions follow [Semantic Versioning](https://semver.org/).

## [Unreleased]

## [0.1.0] - 2026-12-18

First release.

### Added

- Filename patterns: templates like `{show}.S{season}E{episode}*` or regexes with named groups, with fields from folder names too.
- Presets for Plex, Jellyfin/Emby, and Kodi: years, episode titles, multi-episode files, specials, and Windows-safe names.
- `reshelf preview`: the full old to new list, unmatched files, and conflicts (including case-insensitive collisions and long paths), before anything changes.
- `reshelf apply` in `link` (hardlink, the default), `copy`, or `rename` mode. Subtitles and `.nfo` files follow their video.
- A SQLite journal written before each change, so every run can be undone, even one that crashed halfway. `reshelf history` and `reshelf undo`.
- A local HTTP API (`reshelf serve`, `api` extra) for presets, folder browsing, preview, apply, runs, and undo.
- A web GUI (`reshelf gui`): folder picker, live preview with highlighted matches, apply with confirmation, and a History screen with undo.

[Unreleased]: https://github.com/GreenNovaStar/reshelf/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/GreenNovaStar/reshelf/releases/tag/v0.1.0
