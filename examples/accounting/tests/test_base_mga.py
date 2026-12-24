"""Book currency MGA (ariary): invoices, revaluation and the rate convention work from any base.

Run: PYTHONPATH=src-python uv run --with pytest --with sqlmodel --with pydantic --with anyio --with fpdf2 python -m pytest tests/test_base_mga.py -q
"""

from pathlib import Path

import pytest
from sqlmodel import select

from accounting import db
from accounting.errors import LedgerError
from accounting.models import Account, Contact, ExchangeRate, Invoice, Line, Setting
from accounting.services import currency as cur
from accounting.services import invoices as inv_svc
from accounting.services import settings as st
from accounting.services.journal import LineIn, post


@pytest.fixture()
def s(tmp_path: Path):
    db.init(tmp_path / "mga.db")
    with db.session() as session:
        st.save_settings(session, {"currency": "MGA", "multi_currency": "true"})
        c = Contact(name="Client", is_customer=True)
        session.add(c)
        session.commit()
        session.refresh(c)
        session.info["cid"] = c.id
        yield session


def _balance(s, code: str) -> int:
    acc = s.exec(select(Account).where(Account.code == code)).one()
    return sum(x.debit - x.credit for x in s.exec(select(Line).where(Line.account_id == acc.id)))


def test_base_currency_can_be_mga(s):
    assert st.get_settings(s)["currency"] == "MGA"
    assert cur.base_currency(s) == "MGA"


def test_base_cannot_change_once_entries_exist(s):
    post(s, "2026-01-05", "Capital", [LineIn("512", debit=1000), LineIn("101", credit=1000)])
    with pytest.raises(LedgerError, match="cannot change once entries exist"):
        st.save_settings(s, {"currency": "EUR"})


def test_usd_invoice_books_in_ariary(s):
    cur.set_rate(s, "USD", "2026-01-01", 4_500)  # 1 USD = 4 500 MGA
    line = inv_svc.InvoiceLineIn("Prestation", 1, 100_000, 0)  # 1 000,00 USD HT
    inv = inv_svc.issue_invoice(s, s.info["cid"], "2026-01-10", "2026-02-10", [line], currency="USD", rate=4_500)
    assert inv.total_ttc == 450_000_000  # 4 500 000,00 MGA (cents)
    assert inv.total_ttc_fx == 100_000
    receivable = s.exec(select(Line).where(Line.account_id == s.exec(select(Account).where(Account.code == "411")).one().id)).one()
    assert receivable.currency == "USD" and receivable.fx_amount == 100_000


def test_ariary_invoice_is_not_tagged(s):
    line = inv_svc.InvoiceLineIn("Prestation", 1, 100_000, 0)
    inv_svc.issue_invoice(s, s.info["cid"], "2026-01-10", "2026-02-10", [line], currency="MGA")
    receivable = s.exec(select(Line).where(Line.account_id == s.exec(select(Account).where(Account.code == "411")).one().id)).one()
    assert receivable.currency == "" and receivable.fx_amount == 0


def test_revaluation_in_ariary(s):
    cur.set_rate(s, "USD", "2026-01-01", 4_500)
    line = inv_svc.InvoiceLineIn("Prestation", 1, 100_000, 0)
    inv_svc.issue_invoice(s, s.info["cid"], "2026-01-10", "2026-02-10", [line], currency="USD", rate=4_500)
    cur.set_rate(s, "USD", "2026-12-31", 4_800)  # USD stronger: receivable worth more in MGA → gain
    cur.revalue(s, "2026-12-31", "USD")
    assert _balance(s, "411") == 480_000_000
    assert _balance(s, "477") == -30_000_000  # credit: gain of 300 000 MGA
    assert _balance(s, "476") == 0


def test_rate_table_keeps_precision_for_small_rates(s):
    # 1 MGA = 0,000222 USD: stored as base per foreign would be 4 504,5 MGA: fine with micro-units
    row = cur.set_rate(s, "USD", "2026-03-01", 4_504.5)
    assert row.rate_micro == 4_504_500_000


def test_old_rates_are_converted_once(s):
    # a database from before the change: rows held "foreign units per EUR"
    setting = s.get(Setting, cur.CONVENTION_KEY)
    if setting is not None:
        s.delete(setting)
        s.commit()
    row = ExchangeRate(currency="USD", day="2026-01-01", rate_micro=1_100_000)  # 1,10 USD per EUR
    s.add(row)
    s.commit()
    assert cur.migrate_convention(s) == 1
    s.refresh(row)
    assert row.rate_micro == 909_091  # now 0,909091 EUR per USD
    assert cur.migrate_convention(s) == 0  # recorded: not converted twice
