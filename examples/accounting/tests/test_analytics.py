"""Analytical accounting: axes, sections, allocations that must add up to the line.

Run: PYTHONPATH=src-python uv run --with pytest --with sqlmodel --with pydantic --with anyio --with fpdf2 python -m pytest tests/test_analytics.py -q
"""

from pathlib import Path

import pytest
from sqlmodel import select

from accounting import db
from accounting.errors import LedgerError
from accounting.models import Account, Line
from accounting.services import analytics as an
from accounting.services import settings as st
from accounting.services.journal import LineIn, post


@pytest.fixture()
def s(tmp_path: Path):
    db.init(tmp_path / "an.db")
    with db.session() as session:
        st.save_settings(session, {"analytics": "true"})
        an.create_axis(session, "PROJ", "Projets")
        an.create_section(session, "PROJ", "P1", "Projet 1")
        an.create_section(session, "PROJ", "P2", "Projet 2")
        yield session


def _expense_line(s) -> int:
    """The id of the 625 line of a 10 000-cent expense posted to the bank."""
    post(s, "2026-02-01", "Achat", [LineIn("625", debit=10_000), LineIn("512", credit=10_000)])
    acc = s.exec(select(Account).where(Account.code == "625")).one()
    return s.exec(select(Line).where(Line.account_id == acc.id)).one().id


def test_off_by_default(tmp_path: Path):
    db.init(tmp_path / "off.db")
    with db.session() as session:
        with pytest.raises(LedgerError, match="analytical accounting is off"):
            an.create_axis(session, "X", "x")


def test_duplicate_axis_and_section_refused(s):
    with pytest.raises(LedgerError, match="already exists"):
        an.create_axis(s, "PROJ", "again")
    with pytest.raises(LedgerError, match="already exists"):
        an.create_section(s, "PROJ", "P1", "again")


def test_split_must_add_up_to_the_line(s):
    line_id = _expense_line(s)
    with pytest.raises(LedgerError, match="must add up"):
        an.allocate(s, line_id, "PROJ", [{"section": "P1", "amount": 4_000}])


def test_split_and_report(s):
    line_id = _expense_line(s)
    n = an.allocate(s, line_id, "PROJ", [
        {"section": "P1", "amount": 6_000},
        {"section": "P2", "amount": 4_000},
    ])
    assert n == 2
    rep = an.section_report(s, "PROJ", "2026")
    amounts = {r["code"]: r["amount"] for r in rep["sections"]}
    assert amounts == {"P1": 6_000, "P2": 4_000}


def test_reallocating_replaces_the_split(s):
    line_id = _expense_line(s)
    an.allocate(s, line_id, "PROJ", [{"section": "P1", "amount": 10_000}])
    an.allocate(s, line_id, "PROJ", [{"section": "P2", "amount": 10_000}])
    amounts = {r["code"]: r["amount"] for r in an.section_report(s, "PROJ")["sections"]}
    assert amounts == {"P2": 10_000}


def test_unknown_section_refused(s):
    line_id = _expense_line(s)
    with pytest.raises(LedgerError, match="unknown section"):
        an.allocate(s, line_id, "PROJ", [{"section": "ZZ", "amount": 10_000}])


def test_allocations_are_listed_with_the_line(s):
    line_id = _expense_line(s)
    an.allocate(s, line_id, "PROJ", [{"section": "P2", "amount": 10_000}])
    assert an.allocations_of(s, line_id) == [{"axis": "PROJ", "section": "P2", "amount": 10_000}]
    assert an.allocations_of(s, line_id + 999) == []
