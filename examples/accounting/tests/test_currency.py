"""Multi-currency: rates, conversion, unrealised exchange difference (476 loss / 477 gain).

Run: PYTHONPATH=src-python uv run --with pytest --with sqlmodel --with pydantic --with anyio --with fpdf2 python -m pytest tests/test_currency.py -q
"""

from pathlib import Path

import pytest
from sqlmodel import select

from accounting import db
from accounting.errors import LedgerError
from accounting.models import Account, Line
from accounting.services import currency as cur
from accounting.services import settings as st
from accounting.services.journal import LineIn, post


@pytest.fixture()
def s(tmp_path: Path):
    db.init(tmp_path / "cur.db")
    with db.session() as session:
        st.save_settings(session, {"multi_currency": "true"})
        yield session


def balance(s, code: str) -> int:
    acc = s.exec(select(Account).where(Account.code == code)).one()
    lines = s.exec(select(Line).where(Line.account_id == acc.id)).all()
    return sum(x.debit - x.credit for x in lines)


def test_foreign_lines_refused_while_off(tmp_path: Path):
    db.init(tmp_path / "off.db")
    with db.session() as session:
        with pytest.raises(LedgerError, match="multi-currency is off"):
            post(session, "2026-01-05", "x", [LineIn("411", debit=100, currency="USD", fx=100), LineIn("706", credit=100)])


def test_rates_latest_on_or_before(s):
    cur.set_rate(s, "USD", "2026-01-01", 1 / 1.10)
    cur.set_rate(s, "USD", "2026-03-01", 1 / 1.20)
    assert cur.rate_on(s, "USD", "2026-02-15") == 909_091  # 1 / 1.10 EUR per USD
    assert cur.rate_on(s, "USD", "2026-03-10") == 833_333  # 1 / 1.20
    with pytest.raises(LedgerError, match="no USD rate"):
        cur.rate_on(s, "USD", "2025-12-31")


def test_base_and_unknown_currency_have_no_rate(s):
    with pytest.raises(LedgerError, match="base currency"):
        cur.set_rate(s, "EUR", "2026-01-01", 1.0)
    with pytest.raises(LedgerError, match="unknown currency"):
        cur.set_rate(s, "XYZ", "2026-01-01", 1.0)


def test_conversion_rounds_half_away_from_zero():
    # base units per foreign unit, micro-units: 1 USD = 0.92 EUR
    assert cur.to_base(10_000, 920_000) == 9_200  # 100 USD = 92 EUR
    assert cur.to_base(10_050, 920_000) == 9_246  # 100,50 USD × 0,92 = 92,46 EUR
    assert cur.to_base(-10_000, 920_000) == -9_200
    # MGA as base: 1 USD = 4 500 MGA
    assert cur.to_base(10_000, 4_500_000_000) == 45_000_000  # 100 USD = 450 000 MGA (in cents)


def test_receivable_loss_goes_to_476(s):
    cur.set_rate(s, "USD", "2026-01-01", 1 / 1.10)
    post(s, "2026-01-05", "Vente USD", [
        LineIn("411", debit=90_909, currency="USD", fx=100_000),
        LineIn("706", credit=90_909),
    ])
    cur.set_rate(s, "USD", "2026-12-31", 1 / 1.20)  # USD weaker: receivable worth less in EUR
    cur.revalue(s, "2026-12-31", "USD")
    assert balance(s, "411") == 83_333
    assert balance(s, "476") == 7_576  # loss, asset side
    assert balance(s, "477") == 0


def test_payable_gain_goes_to_477(s):
    cur.set_rate(s, "USD", "2026-01-01", 1 / 1.10)
    post(s, "2026-01-05", "Achat USD", [
        LineIn("601", debit=90_909),
        LineIn("401", credit=90_909, currency="USD", fx=100_000),
    ])
    cur.set_rate(s, "USD", "2026-12-31", 1 / 1.20)  # payable worth less in EUR: gain
    cur.revalue(s, "2026-12-31", "USD")
    assert balance(s, "401") == -83_333
    assert balance(s, "477") == -7_576  # gain, liability side (credit)
    assert balance(s, "476") == 0


def test_revaluation_is_not_repeated(s):
    cur.set_rate(s, "USD", "2026-01-01", 1 / 1.10)
    post(s, "2026-01-05", "Vente USD", [
        LineIn("411", debit=90_909, currency="USD", fx=100_000),
        LineIn("706", credit=90_909),
    ])
    cur.set_rate(s, "USD", "2026-12-31", 1 / 1.20)
    assert cur.revalue(s, "2026-12-31", "USD") is not None
    assert cur.revalue(s, "2026-12-31", "USD") is None


def test_base_currency_is_not_revalued(s):
    with pytest.raises(LedgerError, match="base currency is not revalued"):
        cur.revalue(s, "2026-12-31", "EUR")
