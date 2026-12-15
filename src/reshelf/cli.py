"""Command-line interface. Keep this a thin layer over the core modules."""

import typer
from rich.console import Console

from reshelf import __version__

app = typer.Typer(help="Rename media libraries into Plex, Jellyfin, and Kodi layouts, with undo.")
console = Console()


@app.callback()
def _root() -> None:
    """reshelf"""


@app.command()
def version() -> None:
    """Show the reshelf version."""
    console.print(f"reshelf {__version__}")


def main() -> None:
    app()
