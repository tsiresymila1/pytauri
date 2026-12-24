"""Budget: off by default, per-account monthly amounts, comparison with the actual.

Run: PYTHONPATH=src-python uv run --with pytest --with sqlmodel --with pydantic --with anyio --with fpdf2 python -m pytest tests/test_budget.py -q
"""

from pathlib import Path

import pytest

from accounting import db
from accounting.errors import LedgerError
from accounting.services import budget as bd
from accounting.services import settings as st
from accounting.services.journal import LineIn, post


@pytest.fixture()
def s(tmp_path: Path):
    db.init(tmp_path / "budget.db")
    with db.session() as session:
        st.save_settings(session, {"budget": "true"})
        yield session


def test_off_by_default(tmp_path: Path):
    db.init(tmp_path / "off.db")
    with db.session() as session:
        with pytest.raises(LedgerError, match="budget module is off"):
            bd.save_budget(session, 2026, [{"code": "706", "month": 1, "amount": 100}])


def test_save_and_compare(s):
    bd.save_budget(s, 2026, [
        {"code": "706", "month": m, "amount": 100_000} for m in range(1, 13)
    ])
    post(s, "2026-03-10", "Vente", [LineIn("411", debit=120_000), LineIn("706", credit=120_000)])
    r = bd.budget_vs_actual(s, 2026)
    row = next(x for x in r["rows"] if x["code"] == "706")
    assert row["budget"] == 1_200_000
    assert row["actual"] == 120_000
    assert row["gap"] == 120_000 - 1_200_000


def test_saving_twice_replaces_the_month(s):
    bd.save_budget(s, 2026, [{"code": "613", "month": 2, "amount": 50_000}])
    bd.save_budget(s, 2026, [{"code": "613", "month": 2, "amount": 70_000}])
    r = bd.budget_vs_actual(s, 2026)
    assert next(x for x in r["rows"] if x["code"] == "613")["budget"] == 70_000


def test_balance_sheet_account_refused(s):
    with pytest.raises(LedgerError, match="not a revenue or expense account"):
        bd.save_budget(s, 2026, [{"code": "512", "month": 1, "amount": 1}])


def test_bad_month_and_unknown_account(s):
    with pytest.raises(LedgerError, match="month must be"):
        bd.save_budget(s, 2026, [{"code": "706", "month": 13, "amount": 1}])
    with pytest.raises(LedgerError, match="unknown account"):
        bd.save_budget(s, 2026, [{"code": "999999", "month": 1, "amount": 1}])
