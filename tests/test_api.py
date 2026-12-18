import sys
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from typer.testing import CliRunner

from reshelf.api import allowed_hosts_for, create_app
from reshelf.cli import app as cli_app

PATTERN = "{show}.S{season}E{episode}*"


@pytest.fixture
def src(tmp_path: Path) -> Path:
    folder = tmp_path / "src"
    folder.mkdir()
    (folder / "Lost.S01E01.mkv").write_text("video", encoding="utf-8")
    (folder / "Lost.S01E01.en.srt").write_text("subs", encoding="utf-8")
    return folder


@pytest.fixture
def client(tmp_path: Path) -> TestClient:
    return TestClient(create_app(tmp_path / "j.db"), base_url="http://127.0.0.1")


def body(src: Path, tmp_path: Path, **extra: Any) -> dict[str, Any]:
    return {"source": str(src), "dest": str(tmp_path / "lib"), "pattern": PATTERN, **extra}


def test_presets(client: TestClient) -> None:
    response = client.get("/presets")
    assert response.status_code == 200
    assert [p["name"] for p in response.json()] == ["plex", "jellyfin", "kodi"]


def test_preview_returns_plan_and_changes_nothing(
    client: TestClient, src: Path, tmp_path: Path
) -> None:
    response = client.post("/preview", json=body(src, tmp_path, preset="jellyfin"))
    assert response.status_code == 200
    plan = response.json()
    assert plan["ok"] is True
    targets = sorted(Path(op["target"]).name for op in plan["operations"])
    assert targets == ["Lost S01E01.en.srt", "Lost S01E01.mkv"]
    companion = next(op for op in plan["operations"] if op["companion_of"])
    assert companion["companion_of"].endswith("Lost.S01E01.mkv")
    assert companion["match"] is None
    assert not (tmp_path / "lib").exists()


def test_preview_includes_match_details_and_counts(
    client: TestClient, src: Path, tmp_path: Path
) -> None:
    (src / "holiday.mp4").write_text("x", encoding="utf-8")
    plan = client.post("/preview", json=body(src, tmp_path)).json()
    assert plan["kind"] == "episode"
    assert (plan["videos_total"], plan["videos_matched"]) == (2, 1)
    video = next(op for op in plan["operations"] if not op["companion_of"])
    assert video["match"] == {
        "subject": "Lost.S01E01",
        "fields": {"show": "Lost", "season": 1, "episode": 1},
        "spans": {"show": [0, 4], "season": [6, 8], "episode": [9, 11]},
    }
    assert plan["unmatched"] == [
        {"path": str((src / "holiday.mp4").resolve()), "subject": "holiday"}
    ]


@pytest.mark.parametrize(
    ("override", "message"),
    [
        ({"pattern": "{nope}"}, "Unknown field"),
        ({"preset": "winamp"}, "Unknown preset"),
        ({"source": "Z:/definitely/missing"}, "doesn't exist"),
    ],
)
def test_preview_bad_input_is_400(
    client: TestClient, src: Path, tmp_path: Path, override: dict[str, str], message: str
) -> None:
    response = client.post("/preview", json={**body(src, tmp_path), **override})
    assert response.status_code == 400
    assert message in response.json()["detail"]


def test_apply_list_and_undo_round_trip(client: TestClient, src: Path, tmp_path: Path) -> None:
    response = client.post("/apply", json=body(src, tmp_path))
    assert response.status_code == 200
    result = response.json()
    assert result == {"run_id": 1, "done": 2, "ok": True, "error": None}
    target = tmp_path / "lib" / "Lost" / "Season 01" / "Lost - s01e01.mkv"
    assert target.samefile(src / "Lost.S01E01.mkv")

    runs = client.get("/runs").json()
    assert [(r["id"], r["status"], r["mode"], r["files"]) for r in runs] == [
        (1, "applied", "link", 2)
    ]
    detail = client.get("/runs/1").json()
    assert {op["state"] for op in detail["operations"]} == {"done"}

    undone = client.post("/runs/1/undo").json()
    assert undone == {"run_id": 1, "undone": 2, "ok": True, "problems": []}
    assert not (tmp_path / "lib").exists()
    assert client.get("/runs/1").json()["status"] == "undone"

    again = client.post("/runs/1/undo")
    assert again.status_code == 409 and "already undone" in again.json()["detail"]


def test_apply_copy_mode(client: TestClient, src: Path, tmp_path: Path) -> None:
    assert client.post("/apply", json=body(src, tmp_path, mode="copy")).json()["ok"]
    target = tmp_path / "lib" / "Lost" / "Season 01" / "Lost - s01e01.mkv"
    assert not target.samefile(src / "Lost.S01E01.mkv")


def test_apply_with_conflicts_is_409(client: TestClient, src: Path, tmp_path: Path) -> None:
    (src / "dup").mkdir()
    (src / "dup" / "Lost.S01E01.mkv").write_text("other", encoding="utf-8")
    response = client.post("/apply", json=body(src, tmp_path))
    assert response.status_code == 409
    [conflict] = response.json()["detail"]["plan"]["conflicts"]
    assert len(conflict["sources"]) == 2
    assert not (tmp_path / "lib").exists()


def test_bad_mode_is_422(client: TestClient, src: Path, tmp_path: Path) -> None:
    assert client.post("/apply", json=body(src, tmp_path, mode="teleport")).status_code == 422


def test_unknown_run_is_404(client: TestClient) -> None:
    assert client.get("/runs/9").status_code == 404
    assert client.post("/runs/9/undo").status_code == 404


def test_foreign_host_header_is_rejected(tmp_path: Path, src: Path) -> None:
    client = TestClient(create_app(tmp_path / "j.db"), base_url="http://evil.example")
    response = client.post("/apply", json=body(src, tmp_path))
    assert response.status_code == 400
    assert not (tmp_path / "lib").exists()


def test_non_json_content_type_is_rejected(client: TestClient, src: Path, tmp_path: Path) -> None:
    # Browsers send text/plain cross-site without a CORS preflight.
    import json

    response = client.post(
        "/apply", content=json.dumps(body(src, tmp_path)), headers={"content-type": "text/plain"}
    )
    assert response.status_code == 422
    assert not (tmp_path / "lib").exists()


def test_serve_without_api_extra(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(sys.modules, "uvicorn", None)
    result = CliRunner().invoke(cli_app, ["serve"])
    assert result.exit_code == 1
    assert 'uv tool install "reshelf[api] @ git+https://github.com/GreenNovaStar/reshelf"' in (
        result.output
    )


LOCAL = ["127.0.0.1", "localhost", "[::1]"]


@pytest.mark.parametrize(
    ("host", "extra", "allowed", "exposed"),
    [
        ("127.0.0.1", [], LOCAL, False),
        ("localhost", [], LOCAL, False),
        ("::1", [], LOCAL, False),
        ("127.0.0.2", [], [*LOCAL, "127.0.0.2"], False),
        ("192.168.1.5", [], [*LOCAL, "192.168.1.5"], True),
        ("fe80::1", [], [*LOCAL, "[fe80::1]"], True),
        ("127.0.0.1", ["NAS.lan", "10.0.0.2"], [*LOCAL, "nas.lan", "10.0.0.2"], False),
        ("my-pc", [], [*LOCAL, "my-pc"], True),
    ],
)
def test_allowed_hosts_for(host: str, extra: list[str], allowed: list[str], exposed: bool) -> None:
    assert allowed_hosts_for(host, extra) == (allowed, exposed)


@pytest.mark.parametrize("host", ["0.0.0.0", "::"])
def test_allowed_hosts_for_all_interfaces_never_allows_any_host(
    host: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    import socket

    monkeypatch.setattr(socket, "gethostname", lambda: "My-PC")
    monkeypatch.setattr(
        socket,
        "getaddrinfo",
        lambda name, port: [
            (0, 0, 0, "", ("192.168.1.5", 0)),
            (0, 0, 0, "", ("fe80::1%3", 0, 0, 3)),
        ],
    )
    allowed, exposed = allowed_hosts_for(host, [])
    assert exposed
    assert "*" not in allowed
    assert allowed == [*LOCAL, "my-pc", "my-pc.local", "192.168.1.5", "[fe80::1]"]


def test_all_interfaces_still_blocks_dns_rebinding(tmp_path: Path, src: Path) -> None:
    allowed, _ = allowed_hosts_for("0.0.0.0", [])
    client = TestClient(
        create_app(tmp_path / "j.db", allowed_hosts=allowed), base_url="http://evil.example"
    )
    assert client.post("/apply", json=body(src, tmp_path)).status_code == 400
    assert not (tmp_path / "lib").exists()


@pytest.mark.parametrize(
    ("args", "allowed", "warns"),
    [
        (["--host", "127.0.0.1"], LOCAL, False),
        (["--host", "::1"], LOCAL, False),
        (["--host", "192.168.1.5"], [*LOCAL, "192.168.1.5"], True),
        (["--host", "127.0.0.1", "--allow-host", "nas.lan"], [*LOCAL, "nas.lan"], False),
    ],
)
def test_serve_host_rules(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    args: list[str],
    allowed: list[str],
    warns: bool,
) -> None:
    import uvicorn

    import reshelf.api

    calls: dict[str, Any] = {}
    monkeypatch.setattr(uvicorn, "run", lambda app, **kw: calls.update(kw))
    real_create = reshelf.api.create_app
    monkeypatch.setattr(
        reshelf.api,
        "create_app",
        lambda path, allowed_hosts: (
            calls.update(path=path, allowed=allowed_hosts)
            or real_create(path, allowed_hosts=allowed_hosts)
        ),
    )
    result = CliRunner().invoke(
        cli_app, ["serve", *args, "--port", "0", "--journal", str(tmp_path / "j.db")]
    )
    assert result.exit_code == 0, result.output
    assert calls["host"] == args[1] and calls["port"] == 0
    assert calls["allowed"] == allowed
    assert calls["path"] == tmp_path / "j.db"
    assert ("Warning" in result.output) is warns


def test_serve_help_names_the_api_extra() -> None:
    # Rich used to swallow "[api]" from the help text as markup.
    for args in (["--help"], ["serve", "--help"]):
        result = CliRunner().invoke(cli_app, args, env={"COLUMNS": "200"})
        assert 'Needs the optional "api" extra.' in result.output


def applied_run(client: TestClient, src: Path, tmp_path: Path) -> Path:
    assert client.post("/apply", json=body(src, tmp_path)).json()["ok"]
    return tmp_path / "lib" / "Lost" / "Season 01" / "Lost - s01e01.mkv"


@pytest.mark.parametrize(
    "headers",
    [
        # A hidden form on another site: no body, so the JSON content-type check never runs.
        {"origin": "http://evil.example", "content-type": "application/x-www-form-urlencoded"},
        {"sec-fetch-site": "cross-site"},
        {"sec-fetch-site": "same-site", "origin": "http://other.localhost:8765"},
        {"origin": "null"},
        {"origin": "http://127.0.0.1:9999"},
    ],
)
def test_cross_site_undo_is_rejected(
    client: TestClient, src: Path, tmp_path: Path, headers: dict[str, str]
) -> None:
    target = applied_run(client, src, tmp_path)
    response = client.post("/runs/1/undo", headers=headers)
    assert response.status_code == 403
    assert target.exists()
    assert client.get("/runs/1").json()["status"] == "applied"


def test_cross_site_apply_is_rejected(client: TestClient, src: Path, tmp_path: Path) -> None:
    response = client.post(
        "/apply", json=body(src, tmp_path), headers={"sec-fetch-site": "cross-site"}
    )
    assert response.status_code == 403
    assert not (tmp_path / "lib").exists()


@pytest.mark.parametrize(
    "headers",
    [
        {},  # curl, scripts, and other non-browser clients
        {"origin": "http://127.0.0.1", "sec-fetch-site": "same-origin"},  # the served GUI
        {"origin": "http://127.0.0.1"},
        {"sec-fetch-site": "none"},  # typed into the address bar / bookmarks
    ],
)
def test_same_origin_and_non_browser_undo_works(
    client: TestClient, src: Path, tmp_path: Path, headers: dict[str, str]
) -> None:
    target = applied_run(client, src, tmp_path)
    response = client.post("/runs/1/undo", headers=headers)
    assert response.status_code == 200
    assert not target.exists()


def test_cross_site_reads_are_not_blocked(client: TestClient) -> None:
    # GETs change nothing, and without CORS headers other sites can't read the response.
    assert client.get("/presets", headers={"sec-fetch-site": "cross-site"}).status_code == 200


def test_preview_regex_with_non_numeric_number_field_is_not_500(
    client: TestClient, src: Path, tmp_path: Path
) -> None:
    (src / "Lost.SxxE02.mkv").write_text("video", encoding="utf-8")
    response = client.post(
        "/preview",
        json=body(
            src, tmp_path, regex=True, pattern=r"(?P<show>.+)\.S(?P<season>\w+)E(?P<episode>\d+)"
        ),
    )
    assert response.status_code == 200
    assert [Path(u["path"]).name for u in response.json()["unmatched"]] == ["Lost.SxxE02.mkv"]


@pytest.mark.parametrize("bad", ["*", "*.example.com", "nas.lan:8765", "", "  ", "a b"])
def test_allowed_hosts_for_rejects_wildcards_ports_and_blanks(bad: str) -> None:
    with pytest.raises(ValueError):
        allowed_hosts_for("127.0.0.1", [bad])


def test_allowed_hosts_for_drops_a_trailing_dot() -> None:
    assert allowed_hosts_for("127.0.0.1", ["NAS.lan."])[0][-1] == "nas.lan"


def test_allowed_hosts_for_rejects_an_empty_host() -> None:
    with pytest.raises(ValueError):
        allowed_hosts_for("", [])


@pytest.mark.parametrize("args", [["--allow-host", "*"], ["--allow-host", "nas:1"], ["--host", ""]])
def test_serve_rejects_bad_host_options(
    args: list[str], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import uvicorn

    started: list[Any] = []
    # Never start a real server, even if the option is wrongly accepted.
    monkeypatch.setattr(uvicorn, "run", lambda app, **kw: started.append(kw))
    result = CliRunner().invoke(cli_app, ["serve", *args, "--journal", str(tmp_path / "j.db")])
    assert not started
    assert result.exit_code == 2
    assert "Traceback" not in result.output


@pytest.mark.parametrize(
    ("origin", "status"),
    [
        ("http://127.0.0.1:8765", 200),
        ("http://localhost:8765", 403),
        ("http://127.0.0.1", 403),
        ("http://127.0.0.1:9999", 403),
    ],
)
def test_origin_must_match_host_including_port(
    tmp_path: Path, src: Path, origin: str, status: int
) -> None:
    client = TestClient(create_app(tmp_path / "j.db"), base_url="http://127.0.0.1:8765")
    response = client.post("/preview", json=body(src, tmp_path), headers={"origin": origin})
    assert response.status_code == status


def test_vite_dev_proxy_requests_are_allowed(tmp_path: Path, src: Path) -> None:
    # `npm run dev` proxies without changeOrigin: Host stays the dev server's.
    client = TestClient(create_app(tmp_path / "j.db"), base_url="http://localhost:5173")
    response = client.post(
        "/preview", json=body(src, tmp_path), headers={"origin": "http://localhost:5173"}
    )
    assert response.status_code == 200


@pytest.mark.parametrize("route", ["/preview", "/apply"])
def test_json_routes_reject_a_missing_content_type(
    client: TestClient, src: Path, tmp_path: Path, route: str
) -> None:
    import json

    response = client.post(route, content=json.dumps(body(src, tmp_path)), headers={})
    assert response.status_code == 422
    assert not (tmp_path / "lib").exists()


def test_all_interfaces_skips_odd_machine_names(monkeypatch: pytest.MonkeyPatch) -> None:
    import socket

    monkeypatch.setattr(socket, "gethostname", lambda: "Büro PC")
    monkeypatch.setattr(socket, "getaddrinfo", lambda name, port: [])
    assert allowed_hosts_for("0.0.0.0", []) == (LOCAL, True)
