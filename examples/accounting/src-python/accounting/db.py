"""The SQLite file in the app data directory, the chart of accounts and its seed."""

import os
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


_path: Path | None = None
"""The database file in use (backups copy it)."""
PENDING_RESTORE = "pending-restore.sqlite"
"""A restored copy waiting for the next start: it replaces the database before it is opened."""


# the database path, kept in the process environment: a hot reload re-imports this module
# (its globals start empty), but the process and its environment stay
DB_PATH_ENV = "ACCOUNTING_DB_PATH"


def init(path: Path) -> None:
    """Open (or create) the database at `path`; fast SQLite settings; seed the chart."""
    global _engine, _path
    _path = path
    os.environ[DB_PATH_ENV] = str(path)
    pending = path.with_name(PENDING_RESTORE)
    if pending.is_file():
        # a restore was asked while the app ran: apply it now, keep the previous file aside
        if path.exists():
            path.replace(path.with_name(path.name + ".before-restore"))
        for suffix in ("-wal", "-shm"):
            path.with_name(path.name + suffix).unlink(missing_ok=True)
        pending.replace(path)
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
        # exchange rates: one-time switch to "base units per foreign unit" (see services/currency.py)
        from accounting.services.currency import migrate_convention  # noqa: PLC0415

        migrate_convention(s)


def session() -> Session:
    if _engine is None:
        # after a hot reload the module starts again without its engine: reopen the same file
        path = os.environ.get(DB_PATH_ENV)
        assert path, "database not initialised"
        init(Path(path))
    return Session(_engine, expire_on_commit=False)


def _migrate(engine: Engine) -> None:
    """Add the columns introduced after a database was created (create_all does not alter tables)."""
    from sqlalchemy import inspect, text  # noqa: PLC0415

    inspector = inspect(engine)
    wanted = {
        "entry": {"journal": "VARCHAR(3) NOT NULL DEFAULT 'OD'"},
        "line": {
            "letter": "VARCHAR(4)",
            "currency": "VARCHAR(3) NOT NULL DEFAULT ''",
            "fx_amount": "INTEGER NOT NULL DEFAULT 0",
        },
        "quote": {
            "currency": "VARCHAR(3) NOT NULL DEFAULT 'EUR'",
            "rate": "FLOAT NOT NULL DEFAULT 1.0",
            "total_ttc_fx": "INTEGER NOT NULL DEFAULT 0",
        },
        "purchaseinvoice": {
            "currency": "VARCHAR(3) NOT NULL DEFAULT 'EUR'",
            "rate": "FLOAT NOT NULL DEFAULT 1.0",
            "total_ttc_fx": "INTEGER NOT NULL DEFAULT 0",
        },
        "company": {"logo": "TEXT NOT NULL DEFAULT ''"},
        "user": {"photo": "TEXT NOT NULL DEFAULT ''"},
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


def backup_to(target: Path) -> None:
    """A consistent copy of the database while it is in use (SQLite backup API)."""
    import sqlite3  # noqa: PLC0415

    assert _path is not None, "database not initialised"
    src = sqlite3.connect(_path)
    dst = sqlite3.connect(target)
    try:
        src.backup(dst)
    finally:
        dst.close()
        src.close()


def pending_restore_path() -> Path:
    assert _path is not None, "database not initialised"
    return _path.with_name(PENDING_RESTORE)
