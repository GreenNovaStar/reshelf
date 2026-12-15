import ctypes
import os
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from reshelf import folders as folders_module
from reshelf.api import create_app
from reshelf.folders import FolderAccessError, FolderNotFoundError, list_folders


@pytest.fixture
def tree(tmp_path: Path) -> Path:
    for name in ("beta", "Alpha", "gamma", ".hidden"):
        (tmp_path / name).mkdir()
    (tmp_path / "file.mkv").write_text("x", encoding="utf-8")
    return tmp_path


def test_lists_only_visible_subfolders_sorted(tree: Path) -> None:
    listing = list_folders(str(tree))
    assert [f.name for f in listing.folders] == ["Alpha", "beta", "gamma"]
    assert listing.folders[0].path == str(tree / "Alpha")
    assert listing.path == str(tree)
    assert listing.parent == str(tree.parent)
    assert listing.home == str(Path.home())


@pytest.mark.skipif(sys.platform != "win32", reason="Windows hidden attribute")
def test_skips_folders_with_windows_hidden_attribute(tree: Path) -> None:
    hidden_attr = 0x2
    assert ctypes.windll.kernel32.SetFileAttributesW(str(tree / "gamma"), hidden_attr)
    assert [f.name for f in list_folders(str(tree)).folders] == ["Alpha", "beta"]


def test_drive_root_has_no_parent(tmp_path: Path) -> None:
    assert list_folders(tmp_path.anchor).parent is None


def test_top_level_lists_roots() -> None:
    listing = list_folders(None)
    assert listing.path is None and listing.parent is None
    names = [f.path for f in listing.folders]
    if sys.platform == "win32":
        assert os.environ.get("SystemDrive", "C:") + "\\" in names
    else:
        assert names == ["/"]


def test_home_shortcut_expands() -> None:
    assert list_folders("~").path == str(Path.home())


def test_missing_folder(tmp_path: Path) -> None:
    with pytest.raises(FolderNotFoundError):
        list_folders(str(tmp_path / "nope"))
    (tmp_path / "file.txt").write_text("x", encoding="utf-8")
    with pytest.raises(FolderNotFoundError):
        list_folders(str(tmp_path / "file.txt"))


def test_unreadable_folder(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def denied(path):
        raise PermissionError(13, "Permission denied")

    monkeypatch.setattr(folders_module.os, "scandir", denied)
    with pytest.raises(FolderAccessError, match="permission denied"):
        list_folders(str(tmp_path))


def test_api_lists_folders(tree: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    client = TestClient(create_app(tmp_path / "j.db"), base_url="http://127.0.0.1")
    body = client.get("/fs/list", params={"path": str(tree)}).json()
    assert [f["name"] for f in body["folders"]] == ["Alpha", "beta", "gamma"]
    assert body["parent"] == str(tree.parent)

    assert client.get("/fs/list").json()["path"] is None
    assert client.get("/fs/list", params={"path": str(tree / "nope")}).status_code == 404

    def denied(path):
        raise PermissionError(13, "Permission denied")

    monkeypatch.setattr(folders_module.os, "scandir", denied)
    response = client.get("/fs/list", params={"path": str(tree)})
    assert response.status_code == 403 and "permission denied" in response.json()["detail"]
