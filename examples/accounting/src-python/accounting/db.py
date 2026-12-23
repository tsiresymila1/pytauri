"""The SQLite file in the app data directory, the chart of accounts and its seed."""

import threading
from pathlib import Path

from sqlalchemy import event
from sqlalchemy.engine import Engine
from sqlmodel import Session, SQLModel, create_engine, select

from accounting.chart import CHART
from accounting.models import Account

_engine: Engine | None = None
write_lock = threading.Lock()
"""SQLite takes one writer at a time: serialize the commands that write."""


def init(path: Path) -> None:
    """Open (or create) the database at `path`; fast SQLite settings; seed the chart."""
    global _engine
    _engine = create_engine(
        f"sqlite:///{path}", connect_args={"check_same_thread": False}
    )

    @event.listens_for(_engine, "connect")
    def _pragmas(conn, _record):  # noqa: ANN001
        cur = conn.cursor()
        cur.execute("PRAGMA journal_mode=WAL")
        cur.execute("PRAGMA synchronous=NORMAL")
        cur.execute("PRAGMA foreign_keys=ON")
        cur.execute("PRAGMA busy_timeout=5000")
        cur.close()

    SQLModel.metadata.create_all(_engine)
    _migrate(_engine)
    with Session(_engine) as s:
        # add the chart's accounts missing from an older database (e.g. 120/129)
        existing = set(s.exec(select(Account.code)).all())
        s.add_all(
            Account(code=c, name=n, kind=k) for c, n, k in CHART if c not in existing
        )
        s.commit()


def session() -> Session:
    assert _engine is not None, "database not initialised"
    return Session(_engine, expire_on_commit=False)


def _migrate(engine: Engine) -> None:
    """Add the columns introduced after a database was created (create_all does not alter tables)."""
    from sqlalchemy import inspect, text  # noqa: PLC0415

    inspector = inspect(engine)
    wanted = {
        "entry": {"journal": "VARCHAR(3) NOT NULL DEFAULT 'OD'"},
        "line": {"letter": "VARCHAR(4)"},
        "invoice": {
            "kind": "VARCHAR NOT NULL DEFAULT 'invoice'",
            "refers_to": "INTEGER",
            "credited": "BOOLEAN NOT NULL DEFAULT 0",
            "currency": "VARCHAR(3) NOT NULL DEFAULT 'EUR'",
            "rate": "FLOAT NOT NULL DEFAULT 1.0",
            "total_ttc_fx": "INTEGER NOT NULL DEFAULT 0",
        },
    }
    with engine.begin() as conn:
        for table, columns in wanted.items():
            existing = {c["name"] for c in inspector.get_columns(table)}
            for name, ddl in columns.items():
                if name not in existing:
                    conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {name} {ddl}"))
        if "journal" in {c["name"] for c in inspector.get_columns("entry")}:
            conn.execute(
                text(
                    "UPDATE entry SET journal = 'VT' WHERE reference LIKE 'F%' AND journal = 'OD'"
                )
            )
