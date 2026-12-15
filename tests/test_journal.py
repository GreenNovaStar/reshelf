from pathlib import Path

from reshelf.journal import Journal


def start(db: Journal, tmp_path: Path) -> int:
    return db.start_run(
        mode="link",
        source_root=tmp_path / "s",
        dest_root=tmp_path / "d",
        preset="plex",
        pattern="p",
    )


def test_runs_persist_across_connections(tmp_path: Path) -> None:
    path = tmp_path / "nested" / "journal.db"
    with Journal(path) as db:
        run_id = start(db, tmp_path)
        op_id = db.add_operation(run_id, 0, tmp_path / "a", tmp_path / "b")
        db.set_operation_state(op_id, "done", size=3, mtime_ns=42)
        db.add_created_dir(run_id, tmp_path / "d")
        db.set_run_status(run_id, "applied")

    with Journal(path) as db:
        run = db.get_run(run_id)
        assert run is not None and run.status == "applied"
        assert run.source_root == tmp_path / "s"
        [op] = db.operations(run_id)
        assert (op.source, op.target, op.state, op.size, op.mtime_ns) == (
            tmp_path / "a",
            tmp_path / "b",
            "done",
            3,
            42,
        )
        assert db.created_dirs(run_id) == [tmp_path / "d"]


def test_runs_are_listed_newest_first(tmp_path: Path) -> None:
    with Journal(tmp_path / "j.db") as db:
        first, second = start(db, tmp_path), start(db, tmp_path)
        assert [r.id for r in db.runs()] == [second, first]
        assert db.get_run(999) is None


def test_state_update_keeps_fingerprint_and_sets_error(tmp_path: Path) -> None:
    with Journal(tmp_path / "j.db") as db:
        run_id = start(db, tmp_path)
        op_id = db.add_operation(run_id, 0, tmp_path / "a", tmp_path / "b")
        db.set_operation_state(op_id, "done", size=3, mtime_ns=42)
        db.set_operation_state(op_id, "undo_failed", error="changed")
        [op] = db.operations(run_id)
        assert (op.state, op.size, op.error) == ("undo_failed", 3, "changed")
