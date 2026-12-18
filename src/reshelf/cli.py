"""Command-line interface. Keep this a thin layer over the core modules."""

import socket
import sys
import threading
import time
import webbrowser
from datetime import datetime
from enum import StrEnum
from pathlib import Path
from typing import Annotated, Any

import typer
from rich.console import Console
from rich.markup import escape
from rich.table import Table

from reshelf import __version__
from reshelf.apply import apply_plan
from reshelf.journal import DEFAULT_JOURNAL, Journal
from reshelf.patterns import PatternError
from reshelf.planner import Plan, SourceFolderError, plan_from_spec
from reshelf.presets import PRESETS, UnknownPresetError
from reshelf.undo import UndoError, find_run, undo_run

app = typer.Typer(
    help="Rename media libraries into Plex, Jellyfin, and Kodi layouts, with undo.",
    no_args_is_help=True,
)
console = Console()
err = Console(stderr=True)

API_INSTALL = "reshelf[api] @ git+https://github.com/GreenNovaStar/reshelf"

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
JournalOpt = Annotated[
    Path | None,
    typer.Option(
        "--journal",
        envvar="RESHELF_JOURNAL",
        help=f"Journal database used for undo. Default: {DEFAULT_JOURNAL}",
        show_default=False,
    ),
]


class ModeChoice(StrEnum):
    link = "link"
    copy = "copy"
    rename = "rename"


ModeOpt = Annotated[
    ModeChoice,
    typer.Option(
        "--mode",
        "-m",
        help="link: hardlinks, originals untouched (same drive only). "
        "copy: full copies. rename: move the originals.",
    ),
]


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


@app.command(name="apply")
def apply_command(
    source: SourceArg,
    dest: DestOpt,
    pattern: PatternOpt,
    regex: RegexOpt = False,
    preset: PresetOpt = "plex",
    mode: ModeOpt = ModeChoice.link,
    yes: Annotated[bool, typer.Option("--yes", "-y", help="Don't ask for confirmation.")] = False,
    journal: JournalOpt = None,
) -> None:
    """Build the library. Every change is journaled so it can be undone."""
    plan = _make_plan(source, dest, pattern, regex, preset)
    render_plan(plan)
    if not plan.ok:
        err.print("[red]Resolve the conflicts above before applying.[/red]")
        raise typer.Exit(1)
    if not plan.operations:
        console.print("Nothing to do.")
        return
    if not yes:
        typer.confirm(f"Apply {len(plan.operations)} change(s) using {mode.value}?", abort=True)

    with Journal(_journal_path(journal)) as db:
        result = apply_plan(plan, db, mode.value)
    if result.ok:
        console.print(
            f"[green]Run {result.run_id}: {result.done} file(s) done.[/green] "
            f"Undo with: reshelf undo {result.run_id}"
        )
        return
    err.print(
        f"[red]Run {result.run_id} stopped after {result.done} file(s):[/red] "
        f"{escape(result.error or '')}"
    )
    err.print(f"Undo what was done with: reshelf undo {result.run_id}")
    raise typer.Exit(1)


@app.command()
def undo(
    run_id: Annotated[
        int | None, typer.Argument(help="Run to undo. Default: the latest one.", show_default=False)
    ] = None,
    yes: Annotated[bool, typer.Option("--yes", "-y", help="Don't ask for confirmation.")] = False,
    journal: JournalOpt = None,
) -> None:
    """Reverse a run: remove the links/copies it made, or move renamed files back."""
    path = _journal_path(journal)
    if not path.exists():
        err.print("[red]Error:[/red] No runs to undo (no journal yet).")
        raise typer.Exit(1)
    with Journal(path) as db:
        try:
            run = find_run(db, run_id)
        except UndoError as exc:
            err.print(f"[red]Error:[/red] {escape(str(exc))}")
            raise typer.Exit(1) from None
        count = len(db.operations(run.id))
        console.print(
            escape(
                f"Run {run.id} ({run.created_at}, {run.mode}, {count} file(s)): "
                f"{run.source_root} -> {run.dest_root}"
            )
        )
        if not yes:
            typer.confirm(f"Undo run {run.id}?", abort=True)
        result = undo_run(db, run.id)

    console.print(f"[green]Undid {result.undone} file(s) from run {result.run_id}.[/green]")
    if not result.ok:
        err.print(f"[yellow]Kept {len(result.problems)} file(s):[/yellow]")
        for problem in result.problems:
            err.print(f"  {escape(problem)}")
        err.print("Fix these and run the same undo again to retry them.")
        raise typer.Exit(1)


@app.command()
def history(journal: JournalOpt = None) -> None:
    """List past runs."""
    path = _journal_path(journal)
    if not path.exists():
        console.print("No runs yet.")
        return
    with Journal(path) as db:
        runs = db.runs()
        if not runs:
            console.print("No runs yet.")
            return
        table = Table("Run", "When", "Mode", "Files", "Status", "Source -> Destination")
        table.columns[5].overflow = "fold"
        for run in runs:
            table.add_row(
                str(run.id),
                _local_time(run.created_at),
                run.mode,
                str(len(db.operations(run.id))),
                run.status.replace("_", " "),
                escape(f"{run.source_root} -> {run.dest_root}"),
            )
    console.print(table)


@app.command()
def serve(
    host: Annotated[str, typer.Option(help="Address to listen on.")] = "127.0.0.1",
    port: Annotated[int, typer.Option(help="Port to listen on (0 picks a free one).")] = 8765,
    allow_host: Annotated[
        list[str] | None,
        typer.Option(
            metavar="NAME",
            help="Another name or address clients may use to reach this server "
            "(repeatable). This machine's own name and addresses are allowed already.",
        ),
    ] = None,
    journal: JournalOpt = None,
) -> None:
    """Run the local HTTP API and GUI. Needs the optional "api" extra."""
    uvicorn, create_app, allowed_hosts_for = _load_api()
    try:
        allowed_hosts, exposed = allowed_hosts_for(host, allow_host or [])
    except ValueError as exc:
        err.print(f"[red]Error:[/red] {escape(str(exc))}")
        raise typer.Exit(2) from None
    if exposed:
        err.print(
            f"[yellow]Warning:[/yellow] listening on {escape(host)} with [bold]no "
            "authentication[/bold]. Anyone who can reach this address can rename and delete "
            "files in folders you can access."
        )
        err.print(f"Accepted host names: {escape(', '.join(allowed_hosts))}", soft_wrap=True)
    uvicorn.run(
        create_app(_journal_path(journal), allowed_hosts=allowed_hosts), host=host, port=port
    )


@app.command()
def gui(
    port: Annotated[int, typer.Option(help="Port to listen on (0 picks a free one).")] = 8765,
    browser: Annotated[
        bool, typer.Option("--browser/--no-browser", help="Open the GUI in your browser.")
    ] = True,
    journal: JournalOpt = None,
) -> None:
    """Open the reshelf GUI in your browser. Needs the optional "api" extra."""
    uvicorn, create_app, _ = _load_api()
    # Bind first, so a busy port is reported clearly and port 0 gives a real URL to open.
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        sock.bind(("127.0.0.1", port))
    except OSError:
        sock.close()
        err.print(
            f"[red]Error:[/red] Port {port} is already in use. If reshelf is already running, "
            f"open http://127.0.0.1:{port}/ - otherwise pick another port with --port."
        )
        raise typer.Exit(1) from None
    url = f"http://127.0.0.1:{sock.getsockname()[1]}/"

    server = uvicorn.Server(uvicorn.Config(create_app(_journal_path(journal)), log_level="warning"))
    if browser:
        threading.Thread(target=_open_when_started, args=(server, url), daemon=True).start()
    console.print(f"reshelf GUI: {url}  (press Ctrl+C to stop)")
    server.run(sockets=[sock])


def _open_when_started(server: Any, url: str, timeout: float = 15.0) -> None:
    deadline = time.monotonic() + timeout
    while not server.started and time.monotonic() < deadline:
        time.sleep(0.05)
    if server.started:
        webbrowser.open(url)


def _load_api() -> tuple[Any, Any, Any]:
    try:
        import uvicorn

        from reshelf.api import allowed_hosts_for, create_app
    except ImportError:
        # Not a bare `pip install reshelf[api]`: reshelf isn't on PyPI, so that name could
        # resolve to someone else's package.
        err.print("[red]Error:[/red] The API needs the api extra. Install it with:")
        err.print(f'  uv tool install "{escape(API_INSTALL)}"', soft_wrap=True)
        raise typer.Exit(1) from None
    return uvicorn, create_app, allowed_hosts_for


def _local_time(iso: str) -> str:
    return datetime.fromisoformat(iso).astimezone().strftime("%Y-%m-%d %H:%M")


def _journal_path(option: Path | None) -> Path:
    return option if option is not None else DEFAULT_JOURNAL


def _make_plan(source: Path, dest: Path, pattern: str, regex: bool, preset: str) -> Plan:
    try:
        return plan_from_spec(source, dest, pattern, preset, regex=regex)
    except (PatternError, UnknownPresetError, SourceFolderError) as exc:
        err.print(f"[red]Error:[/red] {escape(str(exc.args[0]))}")
        raise typer.Exit(2) from None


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
