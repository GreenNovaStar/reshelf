import tomllib
from pathlib import Path

from typer.testing import CliRunner

from reshelf import __version__
from reshelf.cli import app


def test_version_command_prints_version() -> None:
    result = CliRunner().invoke(app, ["version"])
    assert result.exit_code == 0
    assert __version__ in result.output


def test_version_matches_pyproject() -> None:
    # The release workflow checks the tag against pyproject; this keeps __version__ in step.
    pyproject = Path(__file__).parents[1] / "pyproject.toml"
    assert tomllib.loads(pyproject.read_text(encoding="utf-8"))["project"]["version"] == __version__
