# Releasing

reshelf is distributed from GitHub, not PyPI. When a `v*` tag is pushed, the [release workflow](../.github/workflows/release.yml) builds the package and attaches it to a [GitHub release](https://github.com/GreenNovaStar/reshelf/releases). Users install from the repository (see [installation](../README.md#installation)), so no publishing account or token is needed.

## Cutting a release

1. Make sure `main` is green in CI.
2. Pick the version, following [Semantic Versioning](https://semver.org/).
3. Set it in both places (a test fails if they differ):
   - `version` in `pyproject.toml` (`uv version 0.2.0` does this and updates `uv.lock`)
   - `__version__` in `src/reshelf/__init__.py`
4. In `CHANGELOG.md`, rename `## [Unreleased]` to `## [0.2.0] - YYYY-MM-DD`, add a fresh empty `## [Unreleased]` above it, and update the compare links at the bottom.
5. Commit, then tag and push:

   ```bash
   git tag v0.2.0
   git push origin main v0.2.0
   ```

The workflow then:

1. runs the full [CI](../.github/workflows/ci.yml) on the tagged commit,
2. checks that the tag matches the `pyproject.toml` version and that `CHANGELOG.md` has an entry for it,
3. builds the wheel and sdist (the GUI is already built and committed in `src/reshelf/web/`),
4. creates a GitHub release with those files and that version's changelog entry as the notes.

If any step fails, nothing after it runs. After fixing the problem, delete the tag (`git push origin :v0.2.0`, then `git tag -d v0.2.0`) and tag the fixed commit.
