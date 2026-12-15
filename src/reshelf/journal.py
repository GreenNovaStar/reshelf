"""SQLite record of every run, written before each filesystem change so runs can be undone."""

import sqlite3
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal, Self

Mode = Literal["link", "copy", "rename"]
MODES: tuple[Mode, ...] = ("link", "copy", "rename")
RunStatus = Literal["applying", "applied", "failed", "undone", "partially_undone"]
OpState = Literal["pending", "done", "failed", "undone", "undo_failed"]

DEFAULT_JOURNAL = Path.home() / ".reshelf" / "journal.db"

_SCHEMA = """
CREATE TABLE IF NOT EXISTS runs (
    id INTEGER PRIMARY KEY,
    created_at TEXT NOT NULL,
    mode TEXT NOT NULL,
    source_root TEXT NOT NULL,
    dest_root TEXT NOT NULL,
    preset TEXT NOT NULL,
    pattern TEXT NOT NULL,
    status TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS operations (
    id INTEGER PRIMARY KEY,
    run_id INTEGER NOT NULL REFERENCES runs(id),
    seq INTEGER NOT NULL,
    source TEXT NOT NULL,
    target TEXT NOT NULL,
    state TEXT NOT NULL,
    -- Fingerprint of the target right after it was made, so undo can tell if it changed.
    size INTEGER,
    mtime_ns INTEGER,
    error TEXT
);
CREATE TABLE IF NOT EXISTS created_dirs (
    id INTEGER PRIMARY KEY,
    run_id INTEGER NOT NULL REFERENCES runs(id),
    path TEXT NOT NULL
);
"""


@dataclass(frozen=True)
class Run:
    id: int
    created_at: str
    mode: Mode
    source_root: Path
    dest_root: Path
    preset: str
    pattern: str
    status: RunStatus


@dataclass(frozen=True)
class OperationRecord:
    id: int
    run_id: int
    seq: int
    source: Path
    target: Path
    state: OpState
    size: int | None
    mtime_ns: int | None
    error: str | None


class Journal:
    def __init__(self, path: Path) -> None:
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        # autocommit: each statement is durable on its own, which is the point of the
        # write-ahead entries.
        self._db = sqlite3.connect(path, isolation_level=None)
        self._db.row_factory = sqlite3.Row
        self._db.execute("PRAGMA synchronous = FULL")
        self._db.executescript(_SCHEMA)

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    def close(self) -> None:
        self._db.close()

    def start_run(
        self, *, mode: Mode, source_root: Path, dest_root: Path, preset: str, pattern: str
    ) -> int:
        cur = self._db.execute(
            "INSERT INTO runs (created_at, mode, source_root, dest_root, preset, pattern, status)"
            " VALUES (?, ?, ?, ?, ?, ?, 'applying')",
            (
                datetime.now(UTC).isoformat(timespec="seconds"),
                mode,
                str(source_root),
                str(dest_root),
                preset,
                pattern,
            ),
        )
        return int(cur.lastrowid or 0)

    def set_run_status(self, run_id: int, status: RunStatus) -> None:
        self._db.execute("UPDATE runs SET status = ? WHERE id = ?", (status, run_id))

    def add_operation(self, run_id: int, seq: int, source: Path, target: Path) -> int:
        cur = self._db.execute(
            "INSERT INTO operations (run_id, seq, source, target, state)"
            " VALUES (?, ?, ?, ?, 'pending')",
            (run_id, seq, str(source), str(target)),
        )
        return int(cur.lastrowid or 0)

    def set_operation_state(
        self,
        op_id: int,
        state: OpState,
        *,
        size: int | None = None,
        mtime_ns: int | None = None,
        error: str | None = None,
    ) -> None:
        self._db.execute(
            "UPDATE operations SET state = ?, size = COALESCE(?, size),"
            " mtime_ns = COALESCE(?, mtime_ns), error = ? WHERE id = ?",
            (state, size, mtime_ns, error, op_id),
        )

    def add_created_dir(self, run_id: int, path: Path) -> None:
        self._db.execute(
            "INSERT INTO created_dirs (run_id, path) VALUES (?, ?)", (run_id, str(path))
        )

    def created_dirs(self, run_id: int) -> list[Path]:
        rows = self._db.execute(
            "SELECT path FROM created_dirs WHERE run_id = ? ORDER BY id", (run_id,)
        )
        return [Path(row["path"]) for row in rows]

    def runs(self) -> list[Run]:
        return [_run(row) for row in self._db.execute("SELECT * FROM runs ORDER BY id DESC")]

    def get_run(self, run_id: int) -> Run | None:
        row = self._db.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
        return _run(row) if row else None

    def operations(self, run_id: int) -> list[OperationRecord]:
        rows = self._db.execute("SELECT * FROM operations WHERE run_id = ? ORDER BY seq", (run_id,))
        return [
            OperationRecord(
                id=row["id"],
                run_id=row["run_id"],
                seq=row["seq"],
                source=Path(row["source"]),
                target=Path(row["target"]),
                state=row["state"],
                size=row["size"],
                mtime_ns=row["mtime_ns"],
                error=row["error"],
            )
            for row in rows
        ]


def _run(row: sqlite3.Row) -> Run:
    return Run(
        id=row["id"],
        created_at=row["created_at"],
        mode=row["mode"],
        source_root=Path(row["source_root"]),
        dest_root=Path(row["dest_root"]),
        preset=row["preset"],
        pattern=row["pattern"],
        status=row["status"],
    )
