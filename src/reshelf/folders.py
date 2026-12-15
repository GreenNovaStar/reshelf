"""List folders for a GUI folder picker. Only folder names are exposed, never file contents."""

import os
import stat
import sys
from dataclasses import dataclass, field
from pathlib import Path

_HIDDEN_ATTRS = getattr(stat, "FILE_ATTRIBUTE_HIDDEN", 0) | getattr(
    stat, "FILE_ATTRIBUTE_SYSTEM", 0
)


class FolderNotFoundError(LookupError):
    pass


class FolderAccessError(PermissionError):
    pass


@dataclass(frozen=True)
class Folder:
    name: str
    path: str


@dataclass(frozen=True)
class FolderListing:
    # None means the top level: drives on Windows, "/" elsewhere.
    path: str | None
    # None when path is a drive root or "/", whose parent is the top level.
    parent: str | None
    home: str
    folders: list[Folder] = field(default_factory=list)


def list_folders(path: str | None = None) -> FolderListing:
    home = str(Path.home())
    if not path:
        return FolderListing(path=None, parent=None, home=home, folders=_roots())

    folder = os.path.abspath(os.path.expanduser(path))
    if not os.path.isdir(folder):
        raise FolderNotFoundError(f"Folder doesn't exist: {folder}")

    # A drive root or "/" is its own parent; its parent is the top level.
    as_path = Path(folder)
    parent = None if as_path.parent == as_path else str(as_path.parent)

    try:
        entries = list(os.scandir(folder))
    except PermissionError as exc:
        raise FolderAccessError(f"Can't open {folder}: permission denied") from exc
    except OSError as exc:
        raise FolderAccessError(f"Can't open {folder}: {exc.strerror or exc}") from exc

    folders = [
        Folder(name=entry.name, path=os.path.join(folder, entry.name))
        for entry in entries
        if _is_visible_folder(entry)
    ]
    folders.sort(key=lambda f: f.name.casefold())
    return FolderListing(path=folder, parent=parent, home=home, folders=folders)


def _roots() -> list[Folder]:
    if sys.platform == "win32":
        return [Folder(name=d.rstrip("\\"), path=d) for d in os.listdrives() if os.path.isdir(d)]
    return [Folder(name="/", path="/")]


def _is_visible_folder(entry: os.DirEntry[str]) -> bool:
    if entry.name.startswith("."):
        return False
    try:
        if not entry.is_dir():
            return False
        attrs = getattr(entry.stat(), "st_file_attributes", 0)
    except OSError:
        return False  # vanished or unreadable; just leave it out
    return not attrs & _HIDDEN_ATTRS
