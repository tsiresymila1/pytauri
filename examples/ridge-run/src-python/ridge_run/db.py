"""The SQLite file of the records, in the app data directory."""

import sqlite3
from pathlib import Path

TABLES = {
    ("easy", False): "best_easy",
    ("easy", True): "best_easy_traffic",
    ("medium", False): "best_medium",
    ("medium", True): "best_medium_traffic",
    ("hard", False): "best",  # the names of before the difficulties
    ("hard", True): "best_traffic",
}
"""The records, by difficulty, without and with traffic."""

_path: Path | None = None


def init(path: Path) -> None:
    global _path
    path.parent.mkdir(parents=True, exist_ok=True)
    _path = path
    with connect() as c:
        for table in TABLES.values():
            c.execute(
                f"CREATE TABLE IF NOT EXISTS {table}"
                " (seed INTEGER PRIMARY KEY, time_ms INTEGER NOT NULL, ghost TEXT NOT NULL)"
            )
    c.close()


def connect() -> sqlite3.Connection:
    assert _path is not None, "db.init() was not called"
    return sqlite3.connect(_path)
