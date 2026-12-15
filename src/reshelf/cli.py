"""Command-line interface. Keep this a thin layer over the core modules."""

import sys
from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console
from rich.markup import escape
from rich.table import Table

from reshelf import __version__
from reshelf.patterns import PatternError, compile_pattern
from reshelf.planner import Plan, build_plan
from reshelf.presets import PRESETS, UnknownPresetError, get_preset

app = typer.Typer(
    help="Rename media libraries into Plex, Jellyfin, and Kodi layouts, with undo.",
    no_args_is_help=True,
)
console = Console()
err = Console(stderr=True)

SourceArg = Annotated[
    Path,
    typer.Argument(help="Folder containing your current files.", exists=True, file_okay=False),
]
DestOpt = Annotated[
    Path, typer.Option("--dest", "-d", help="Folder where the organized library goes.")
]
PatternOpt = Annotated[
    str,
    typer.Option(
        "--pattern",
        "-p",
        help="How your files are named now, e.g. '{show}.S{season}E{episode}*'.",
    ),
]
RegexOpt = Annotated[
    bool, typer.Option("--regex", help="Treat --pattern as a regex with named groups.")
]
PresetOpt = Annotated[str, typer.Option("--preset", help=f"Target layout: {', '.join(PRESETS)}.")]


@app.callback()
def _root() -> None:
    """reshelf"""


@app.command()
def version() -> None:
    """Show the reshelf version."""
    console.print(f"reshelf {__version__}")


@app.command()
def presets() -> None:
    """List the available target layouts."""
    table = Table("Preset", "Layout")
    for preset in PRESETS.values():
        table.add_row(preset.name, preset.description)
    console.print(table)


@app.command()
def preview(
    source: SourceArg,
    dest: DestOpt,
    pattern: PatternOpt,
    regex: RegexOpt = False,
    preset: PresetOpt = "plex",
) -> None:
    """Show what would be renamed, without changing anything."""
    plan = _make_plan(source, dest, pattern, regex, preset)
    render_plan(plan)
    if not plan.ok:
        raise typer.Exit(1)


def _make_plan(source: Path, dest: Path, pattern: str, regex: bool, preset: str) -> Plan:
    try:
        compiled = compile_pattern(pattern, regex=regex)
        target_preset = get_preset(preset)
    except (PatternError, UnknownPresetError) as exc:
        err.print(f"[red]Error:[/red] {exc.args[0]}")
        raise typer.Exit(2) from None
    return build_plan(source, dest, compiled, target_preset)


def render_plan(plan: Plan) -> None:
    if plan.operations:
        table = Table("From", "To", title=escape(f"{plan.source_root}  ->  {plan.dest_root}"))
        table.columns[0].overflow = table.columns[1].overflow = "fold"
        for op in plan.operations:
            style = "dim" if op.companion_of else None
            table.add_row(
                _rel(op.source, plan.source_root), _rel(op.target, plan.dest_root), style=style
            )
        console.print(table)

    if plan.conflicts:
        console.print(f"\n[red bold]Conflicts ({len(plan.conflicts)}):[/red bold]")
        for conflict in plan.conflicts:
            console.print(
                f"  [red]{_rel(conflict.target, plan.dest_root)}[/red]: {conflict.reason}"
            )
            for source in conflict.sources:
                console.print(f"    <- {_rel(source, plan.source_root)}")

    if plan.unmatched:
        console.print(f"\n[yellow]Didn't match the pattern ({len(plan.unmatched)}):[/yellow]")
        for path in plan.unmatched:
            console.print(f"  {_rel(path, plan.source_root)}")

    for warning in plan.warnings:
        console.print(f"[yellow]Warning:[/yellow] {escape(warning)}")

    console.print(
        f"\n{len(plan.operations)} to rename, {len(plan.skipped)} already in place, "
        f"{len(plan.unmatched)} unmatched, {len(plan.conflicts)} conflicts."
    )


def _rel(path: Path, root: Path) -> str:
    """Path relative to root, escaped so names like '[Group] Show' aren't read as markup."""
    try:
        text = path.relative_to(root).as_posix()
    except ValueError:
        text = str(path)
    return escape(text)


def main() -> None:
    # Legacy Windows consoles use cp1252; a file name it can't encode (e.g. Japanese
    # titles) should print as "?" rather than crash the command.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")
    app()
