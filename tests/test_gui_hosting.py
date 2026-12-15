import socket
import threading
from pathlib import Path
from typing import Any

import pytest
import uvicorn
from fastapi.testclient import TestClient
from typer.testing import CliRunner

from reshelf import __version__, cli
from reshelf.api import WEB_DIR, create_app
from reshelf.cli import app as cli_app


@pytest.fixture
def web_dir(tmp_path: Path) -> Path:
    folder = tmp_path / "web"
    (folder / "assets").mkdir(parents=True)
    (folder / "index.html").write_text("<!doctype html><div id=root></div>", encoding="utf-8")
    (folder / "assets" / "app.js").write_text("console.log('hi')", encoding="utf-8")
    return folder


def client_for(tmp_path: Path, web_dir: Path) -> TestClient:
    return TestClient(create_app(tmp_path / "j.db", web_dir=web_dir), base_url="http://127.0.0.1")


def test_gui_is_served_at_root_alongside_the_api(tmp_path: Path, web_dir: Path) -> None:
    client = client_for(tmp_path, web_dir)
    root = client.get("/")
    assert root.status_code == 200 and "<div id=root>" in root.text
    assert client.get("/assets/app.js").text == "console.log('hi')"
    assert client.get("/presets").json()[0]["name"] == "plex"
    assert client.get("/docs").status_code == 200


def test_gui_routes_still_require_a_local_host(tmp_path: Path, web_dir: Path) -> None:
    client = TestClient(create_app(tmp_path / "j.db", web_dir=web_dir), base_url="http://evil.test")
    assert client.get("/").status_code == 400


def test_missing_gui_build_explains_itself(tmp_path: Path) -> None:
    client = client_for(tmp_path, tmp_path / "not-built")
    response = client.get("/")
    assert response.status_code == 200
    assert "hasn't been built" in response.text
    assert client.get("/presets").status_code == 200


def test_info_reports_version_and_journal(tmp_path: Path, web_dir: Path) -> None:
    assert client_for(tmp_path, web_dir).get("/info").json() == {
        "version": __version__,
        "journal": str(tmp_path / "j.db"),
    }


def test_built_gui_is_committed_in_the_package() -> None:
    # The GUI is built with npm and committed; installs don't run Node.
    assert (WEB_DIR / "index.html").is_file()
    assert any((WEB_DIR / "assets").glob("*.js"))


class FakeServer:
    instances: list["FakeServer"] = []
    # When True, run() waits (like a real server) until the browser has been opened.
    wait_for_browser = True

    def __init__(self, config: Any) -> None:
        self.config = config
        self.started = False
        self.port: int | None = None
        self.opened = threading.Event()
        FakeServer.instances.append(self)

    def run(self, sockets: list[socket.socket]) -> None:
        self.port = sockets[0].getsockname()[1]
        self.started = True
        if self.wait_for_browser:
            self.opened.wait(5)
        for sock in sockets:
            sock.close()


@pytest.fixture
def fake_server(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    FakeServer.instances.clear()
    monkeypatch.setattr(FakeServer, "wait_for_browser", True)
    opened: list[str] = []
    monkeypatch.setattr(uvicorn, "Server", FakeServer)

    def open_url(url: str) -> bool:
        opened.append(url)
        FakeServer.instances[-1].opened.set()
        return True

    monkeypatch.setattr(cli.webbrowser, "open", open_url)
    return opened


def test_gui_command_serves_and_opens_browser(tmp_path: Path, fake_server: list[str]) -> None:
    result = CliRunner().invoke(
        cli_app, ["gui", "--port", "0", "--journal", str(tmp_path / "j.db")]
    )
    assert result.exit_code == 0, result.output
    url = f"http://127.0.0.1:{FakeServer.instances[-1].port}/"
    assert fake_server == [url]
    assert f"reshelf GUI: {url}" in result.output


def test_gui_command_without_browser(
    tmp_path: Path, fake_server: list[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(FakeServer, "wait_for_browser", False)
    result = CliRunner().invoke(
        cli_app, ["gui", "--port", "0", "--no-browser", "--journal", str(tmp_path / "j.db")]
    )
    assert result.exit_code == 0, result.output
    assert fake_server == []


def test_gui_command_reports_busy_port(tmp_path: Path) -> None:
    blocker = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    blocker.bind(("127.0.0.1", 0))
    blocker.listen()
    port = blocker.getsockname()[1]
    try:
        result = CliRunner().invoke(
            cli_app, ["gui", "--port", str(port), "--journal", str(tmp_path / "j.db")]
        )
    finally:
        blocker.close()
    assert result.exit_code == 1
    assert f"Port {port} is already in use" in result.output
