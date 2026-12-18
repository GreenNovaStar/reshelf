"""Local HTTP API over the core engine, for GUIs. Requires the `api` extra.

This API renames and deletes files, so it is meant for the local machine only:
- requests must carry a localhost Host header, which blocks DNS-rebinding pages;
- JSON bodies require Content-Type: application/json (FastAPI's default), and no
  CORS headers are sent, so other websites can't read its responses;
- requests that change something are refused when the browser marks them as coming
  from another site, since routes without a body (undo) can be sent by a plain form.
"""

import ipaddress
import re
import socket
from collections.abc import Awaitable, Callable
from dataclasses import asdict
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.staticfiles import StaticFiles

from reshelf import __version__
from reshelf.apply import PlanHasConflictsError, apply_plan
from reshelf.folders import FolderAccessError, FolderNotFoundError, list_folders
from reshelf.journal import Journal, Mode, Run
from reshelf.patterns import PatternError, PatternMatch
from reshelf.planner import Plan, SourceFolderError, plan_from_spec
from reshelf.presets import PRESETS, UnknownPresetError
from reshelf.undo import UndoError, find_run, undo_run

# Host header values, as Starlette parses them (IPv6 keeps its brackets).
LOCAL_HOSTS = ["127.0.0.1", "localhost", "[::1]"]
SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}
# Built GUI (web/ compiled by `npm run build`), shipped inside the package.
WEB_DIR = Path(__file__).parent / "web"

_GUI_MISSING = """<!doctype html><title>reshelf</title>
<p>The reshelf GUI hasn't been built. Run <code>npm install && npm run build</code> in
<code>web/</code>, or use the API directly (see <a href="/docs">/docs</a>).</p>"""


# A host name or IPv4 address, as it appears in a Host header without the port.
_HOST_NAME = re.compile(r"[a-z0-9_-]+(\.[a-z0-9_-]+)*")


def _host_value(name: str) -> str:
    """How `name` appears in a Host header: lowercase, IPv6 in brackets, no zone id,
    no trailing dot. Raises ValueError for anything that isn't one plain host."""
    name = name.strip().lower().removeprefix("[").removesuffix("]").split("%")[0]
    try:
        address = ipaddress.ip_address(name)
    except ValueError:
        name = name.removesuffix(".")
        # Rejects "*" and "*.example.com" too: Starlette treats them as wildcards, and
        # "*" turns the Host check off entirely.
        if not _HOST_NAME.fullmatch(name):
            raise ValueError(
                f"{name!r} isn't a host name or address (no wildcards, ports, or spaces)."
            ) from None
        return name
    return f"[{address}]" if address.version == 6 else str(address)


def allowed_hosts_for(host: str, extra: list[str]) -> tuple[list[str], bool]:
    """The Host headers to accept when listening on `host`, and whether other machines
    can reach the server.

    Never returns "*": accepting any Host would let a DNS-rebinding page on any domain
    drive the API. Listening on all interfaces accepts this machine's own name and
    addresses; anything else (a NAS alias, a reverse proxy) must be passed in `extra`.
    """
    if not host.strip():
        raise ValueError("The address to listen on can't be empty.")
    allowed = list(LOCAL_HOSTS)

    def add(name: str) -> None:
        value = _host_value(name)
        if value not in allowed:
            allowed.append(value)

    def add_own(name: str) -> None:
        # Names from the OS can't be fixed by the user, so skip any odd one instead.
        try:
            add(name)
        except ValueError:
            pass

    bare = host.strip().removeprefix("[").removesuffix("]")
    try:
        address = ipaddress.ip_address(bare)
    except ValueError:
        address = None
    if address is not None and address.is_unspecified:
        machine = socket.gethostname()
        add_own(machine)
        add_own(f"{machine}.local")
        try:
            infos = socket.getaddrinfo(machine, None)
        except OSError:
            infos = []
        for info in infos:
            add_own(str(info[4][0]))
        exposed = True
    else:
        add(bare)
        exposed = bare.lower() != "localhost" and not (address is not None and address.is_loopback)
    for name in extra:
        add(name)
    return allowed, exposed


def is_cross_site(request: Request) -> bool:
    """Whether a browser sent this request on behalf of another site.

    Clients outside a browser (curl, scripts, desktop shells) send neither header and
    are allowed; the Host check already keeps the API to this machine.
    """
    fetch_site = request.headers.get("sec-fetch-site")
    if fetch_site is not None:
        return fetch_site not in ("same-origin", "none")
    origin = request.headers.get("origin")
    if origin is None:
        return False
    # Older browsers without Sec-Fetch-*: the page's origin must be this server.
    return urlsplit(origin).netloc != request.headers.get("host", "")


class PlanRequest(BaseModel):
    source: Path
    dest: Path
    pattern: str
    regex: bool = False
    preset: str = "plex"


class ApplyRequest(PlanRequest):
    mode: Mode = "link"


def create_app(
    journal_path: Path, *, allowed_hosts: list[str] | None = None, web_dir: Path = WEB_DIR
) -> FastAPI:
    app = FastAPI(title="reshelf", version=__version__)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=allowed_hosts or LOCAL_HOSTS)

    @app.middleware("http")
    async def refuse_cross_site_changes(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        if request.method not in SAFE_METHODS and is_cross_site(request):
            return JSONResponse(
                {"detail": "Cross-site requests can't change anything."}, status_code=403
            )
        return await call_next(request)

    def journal() -> Journal:
        # One connection per request: sync endpoints run on a thread pool and
        # sqlite connections can't be shared across threads.
        return Journal(journal_path)

    @app.get("/info")
    def info() -> dict[str, str]:
        return {"version": __version__, "journal": str(journal_path)}

    @app.get("/presets")
    def list_presets() -> list[dict[str, str]]:
        return [{"name": p.name, "description": p.description} for p in PRESETS.values()]

    @app.get("/fs/list")
    def browse(path: str | None = None) -> dict[str, Any]:
        try:
            listing = list_folders(path)
        except FolderNotFoundError as exc:
            raise HTTPException(404, str(exc)) from None
        except FolderAccessError as exc:
            raise HTTPException(403, str(exc)) from None
        return {
            "path": listing.path,
            "parent": listing.parent,
            "home": listing.home,
            "folders": [{"name": f.name, "path": f.path} for f in listing.folders],
        }

    @app.post("/preview")
    def preview(request: PlanRequest) -> dict[str, Any]:
        return plan_to_dict(_plan(request))

    @app.post("/apply")
    def apply(request: ApplyRequest) -> dict[str, Any]:
        plan = _plan(request)
        with journal() as db:
            try:
                result = apply_plan(plan, db, request.mode)
            except PlanHasConflictsError as exc:
                raise HTTPException(
                    409, {"message": str(exc), "plan": plan_to_dict(plan)}
                ) from None
        return {
            "run_id": result.run_id,
            "done": result.done,
            "ok": result.ok,
            "error": result.error,
        }

    @app.get("/runs")
    def list_runs() -> list[dict[str, Any]]:
        with journal() as db:
            return [_run_to_dict(run, len(db.operations(run.id))) for run in db.runs()]

    @app.get("/runs/{run_id}")
    def get_run(run_id: int) -> dict[str, Any]:
        with journal() as db:
            run = db.get_run(run_id)
            if run is None:
                raise HTTPException(404, f"Run {run_id} doesn't exist.")
            ops = db.operations(run_id)
        return {
            **_run_to_dict(run, len(ops)),
            "operations": [
                {
                    "source": str(op.source),
                    "target": str(op.target),
                    "state": op.state,
                    "error": op.error,
                }
                for op in ops
            ],
        }

    @app.post("/runs/{run_id}/undo")
    def undo(run_id: int) -> dict[str, Any]:
        with journal() as db:
            if db.get_run(run_id) is None:
                raise HTTPException(404, f"Run {run_id} doesn't exist.")
            try:
                find_run(db, run_id)
            except UndoError as exc:
                raise HTTPException(409, str(exc)) from None
            result = undo_run(db, run_id)
        return {
            "run_id": result.run_id,
            "undone": result.undone,
            "ok": result.ok,
            "problems": result.problems,
        }

    # Mounted last so API routes take precedence; the GUI uses hash routing, so it
    # never needs paths other than "/" and its assets.
    if (web_dir / "index.html").is_file():
        app.mount("/", StaticFiles(directory=web_dir, html=True), name="gui")
    else:

        @app.get("/", response_class=HTMLResponse, include_in_schema=False)
        def gui_missing() -> str:
            return _GUI_MISSING

    return app


def plan_to_dict(plan: Plan) -> dict[str, Any]:
    return {
        "source_root": str(plan.source_root),
        "dest_root": str(plan.dest_root),
        "ok": plan.ok,
        "kind": plan.kind,
        "videos_total": plan.videos_total,
        "videos_matched": plan.videos_matched,
        "operations": [
            {
                "source": str(op.source),
                "target": str(op.target),
                "companion_of": str(op.companion_of) if op.companion_of else None,
                "match": _match_to_dict(op.match),
            }
            for op in plan.operations
        ],
        "unmatched": [
            {"path": str(p), "subject": plan.subjects.get(p, "")} for p in plan.unmatched
        ],
        "skipped": [str(p) for p in plan.skipped],
        "conflicts": [
            {
                "target": str(c.target),
                "sources": [str(s) for s in c.sources],
                "reason": c.reason,
            }
            for c in plan.conflicts
        ],
        "warnings": plan.warnings,
    }


def _match_to_dict(match: PatternMatch | None) -> dict[str, Any] | None:
    if match is None:
        return None
    fields = {k: v for k, v in asdict(match.info).items() if v is not None and k != "kind"}
    return {
        "subject": match.subject,
        "fields": fields,
        "spans": {name: list(span) for name, span in match.spans.items()},
    }


def _plan(request: PlanRequest) -> Plan:
    try:
        return plan_from_spec(
            request.source, request.dest, request.pattern, request.preset, regex=request.regex
        )
    except (PatternError, UnknownPresetError, SourceFolderError) as exc:
        raise HTTPException(400, str(exc.args[0])) from None


def _run_to_dict(run: Run, file_count: int) -> dict[str, Any]:
    return {
        "id": run.id,
        "created_at": run.created_at,
        "mode": run.mode,
        "source_root": str(run.source_root),
        "dest_root": str(run.dest_root),
        "preset": run.preset,
        "pattern": run.pattern,
        "status": run.status,
        "files": file_count,
    }
