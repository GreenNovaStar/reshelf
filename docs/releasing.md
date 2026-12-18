# Releasing

Releases are published to [PyPI](https://pypi.org/project/reshelf/) by GitHub Actions when a `v*` tag is pushed. No API token is stored anywhere: the [release workflow](../.github/workflows/release.yml) uses PyPI [trusted publishing](https://docs.pypi.org/trusted-publishers/).

## One-time setup

1. On PyPI, add a trusted publisher for the `reshelf` project (before the first release, add it as a *pending* publisher under **Your account → Publishing**):
   - Owner: `GreenNovaStar`, repository: `reshelf`
   - Workflow: `release.yml`
   - Environment: `pypi`
2. On GitHub, create the `pypi` environment (**Settings → Environments**). Adding yourself as a required reviewer makes every publish wait for your approval.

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
4. publishes them to PyPI,
5. creates a GitHub release with the same files and that version's changelog entry as the notes.

If any step fails, nothing after it runs. A version can't be uploaded to PyPI twice, so if publishing fails after the upload started, fix the problem and release the next patch version.
