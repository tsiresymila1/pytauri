"""The SQLite file of the records, in the app data directory."""

import sqlite3
from pathlib import Path

_path: Path | None = None


def init(path: Path) -> None:
    global _path
    path.parent.mkdir(parents=True, exist_ok=True)
    _path = path
    with connect() as c:
        c.execute(
            "CREATE TABLE IF NOT EXISTS best"
            " (seed INTEGER PRIMARY KEY, time_ms INTEGER NOT NULL, ghost TEXT NOT NULL)"
        )
    c.close()


def connect() -> sqlite3.Connection:
    assert _path is not None, "db.init() was not called"
    return sqlite3.connect(_path)
