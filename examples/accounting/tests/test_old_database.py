"""A database created before a column existed must be upgraded by db.init, not fail at runtime.

Run: PYTHONPATH=src-python uv run --with pytest --with sqlmodel --with pydantic --with anyio --with fpdf2 python -m pytest tests/test_old_database.py -q
"""

from pathlib import Path

from sqlalchemy import inspect, text
from sqlmodel import select

from accounting import db
from accounting.models import Line
from accounting.services import lettering as lett_svc


def _columns(engine, table: str) -> set[str]:
    return {c["name"] for c in inspect(engine).get_columns(table)}


def test_missing_line_columns_are_added(tmp_path: Path):
    path = tmp_path / "old.db"
    db.init(path)
    engine = db._engine
    with engine.begin() as conn:
        conn.execute(text("ALTER TABLE line DROP COLUMN currency"))
        conn.execute(text("ALTER TABLE line DROP COLUMN fx_amount"))
    assert "currency" not in _columns(engine, "line")

    db.init(path)  # the upgrade runs at start-up

    assert {"currency", "fx_amount"} <= _columns(db._engine, "line")
    with db.session() as s:
        assert s.exec(select(Line)).all() == []  # the tables answer
        assert isinstance(lett_svc.open_lines(s, "411", None), list)  # the screen that failed


def test_session_survives_a_module_reload(tmp_path: Path):
    """A hot reload re-imports the db module with no engine: sessions must reopen the same file."""
    db.init(tmp_path / "reload.db")
    db._engine = None  # what a reloaded module starts with
    with db.session() as s:
        assert s.exec(select(Line)).all() == []
