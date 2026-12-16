"""Private SQLite state and append-only application events, committed together."""

import json
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path

from .workflow import Data, encode


class Store:
    def __init__(self, path: str | Path) -> None:
        self.db = sqlite3.connect(path, timeout=10, isolation_level=None)
        self.db.row_factory = sqlite3.Row
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS runs (
            id TEXT PRIMARY KEY, plan TEXT NOT NULL, status TEXT NOT NULL,
            position INTEGER NOT NULL, data TEXT NOT NULL, pending TEXT);
        CREATE TABLE IF NOT EXISTS events (
            seq INTEGER PRIMARY KEY, run_id TEXT NOT NULL, at TEXT NOT NULL,
            kind TEXT NOT NULL, detail TEXT NOT NULL);
        """)

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        self.db.execute("BEGIN IMMEDIATE")
        try:
            yield self.db
            self.db.commit()
        except BaseException:
            self.db.rollback()
            raise

    def log(self, run_id: str, kind: str, **detail: object) -> None:
        self.db.execute(
            "INSERT INTO events(run_id,at,kind,detail) VALUES (?,?,?,?)",
            (run_id, datetime.now(UTC).isoformat(), kind, encode(detail)),
        )

    def get(self, run_id: str) -> sqlite3.Row:
        row = self.db.execute("SELECT * FROM runs WHERE id=?", (run_id,)).fetchone()
        if not isinstance(row, sqlite3.Row):
            raise KeyError("Unknown run")
        return row

    def events(self, run_id: str) -> list[Data]:
        self.get(run_id)
        rows = self.db.execute("SELECT * FROM events WHERE run_id=? ORDER BY seq", (run_id,))
        return [{**dict(r), "detail": json.loads(r["detail"])} for r in rows]
