"""Foreign-currency invoices: the receivable carries the currency and the foreign amount, so the
year-end revaluation sees it. Off unless the multi-currency parameter is on.

Run: PYTHONPATH=src-python uv run --with pytest --with sqlmodel --with pydantic --with anyio --with fpdf2 python -m pytest tests/test_fx_invoices.py -q
"""

from pathlib import Path

import pytest
from sqlmodel import select

from accounting import db
from accounting.models import Account, Contact, Line
from accounting.services import currency as cur
from accounting.services import invoices as inv_svc
from accounting.services import settings as st


@pytest.fixture()
def s(tmp_path: Path):
    db.init(tmp_path / "fx.db")
    with db.session() as session:
        st.save_settings(session, {"multi_currency": "true"})
        c = Contact(name="Client US", is_customer=True)
        session.add(c)
        session.commit()
        session.refresh(c)
        session.info["cid"] = c.id
        yield session


def _receivable_lines(s):
    acc = s.exec(select(Account).where(Account.code == "411")).one()
    return s.exec(select(Line).where(Line.account_id == acc.id)).all()


def test_usd_invoice_tags_the_receivable(s):
    line = inv_svc.InvoiceLineIn("Prestation", 1, 100_000, 0)  # 1 000,00 USD HT, no VAT
    cur.set_rate(s, "USD", "2026-01-01", 1 / 1.10)  # book rate: 1 USD = 1/1.10 EUR → invoice rate below
    inv = inv_svc.issue_invoice(s, s.info["cid"], "2026-01-10", "2026-02-10", [line], currency="USD", rate=1 / 1.10)
    (receivable,) = _receivable_lines(s)
    assert receivable.currency == "USD"
    assert receivable.fx_amount == 100_000
    assert receivable.debit == inv.total_ttc


def test_eur_invoice_is_not_tagged(s):
    line = inv_svc.InvoiceLineIn("Prestation", 1, 100_000, 0)
    inv_svc.issue_invoice(s, s.info["cid"], "2026-01-10", "2026-02-10", [line])
    (receivable,) = _receivable_lines(s)
    assert receivable.currency == ""
    assert receivable.fx_amount == 0


def test_no_tag_while_multi_currency_is_off(tmp_path: Path):
    db.init(tmp_path / "off.db")
    with db.session() as session:
        c = Contact(name="Client", is_customer=True)
        session.add(c)
        session.commit()
        session.refresh(c)
        line = inv_svc.InvoiceLineIn("Prestation", 1, 100_000, 0)
        inv_svc.issue_invoice(session, c.id, "2026-01-10", "2026-02-10", [line], currency="USD", rate=0.9)
        (receivable,) = _receivable_lines(session)
        assert receivable.currency == ""


def test_usd_invoice_is_revalued_at_year_end(s):
    cur.set_rate(s, "USD", "2026-01-01", 1 / 1.10)
    line = inv_svc.InvoiceLineIn("Prestation", 1, 100_000, 0)
    inv_svc.issue_invoice(s, s.info["cid"], "2026-01-10", "2026-02-10", [line], currency="USD", rate=1 / 1.10)
    cur.set_rate(s, "USD", "2026-12-31", 1 / 1.20)
    entry = cur.revalue(s, "2026-12-31", "USD")
    assert entry is not None
    acc476 = s.exec(select(Account).where(Account.code == "476")).one()
    loss = s.exec(select(Line).where(Line.account_id == acc476.id)).one()
    assert loss.debit > 0



def test_usd_purchase_tags_the_supplier_and_is_revalued(s):
    from sqlmodel import select as sel  # noqa: PLC0415

    from accounting.services import purchases as pur_svc  # noqa: PLC0415

    c = Contact(name="Fournisseur US", is_supplier=True, is_customer=False)
    s.add(c)
    s.commit()
    s.refresh(c)
    cur.set_rate(s, "USD", "2026-01-01", 1 / 1.10)
    # 1 000,00 USD HT, no VAT, booked at 1/1.10 EUR per USD
    pur_svc.create_purchase(
        s, c.id, "2026-01-05", "2026-02-05", "F-US-1", "Licence", "601",
        100_000, vat_rate=0, currency="USD", rate=1 / 1.10,
    )
    acc = s.exec(sel(Account).where(Account.code == "401")).one()
    (supplier,) = s.exec(sel(Line).where(Line.account_id == acc.id)).all()
    assert supplier.currency == "USD"
    assert supplier.fx_amount == 100_000
    cur.set_rate(s, "USD", "2026-12-31", 1 / 1.20)  # USD weaker: payable worth less in EUR → gain
    cur.revalue(s, "2026-12-31", "USD")
    acc477 = s.exec(sel(Account).where(Account.code == "477")).one()
    gain = s.exec(sel(Line).where(Line.account_id == acc477.id)).one()
    assert gain.credit > 0


def _usd_invoice(s, rate: float = 0.9):
    """1 000,00 USD HT invoice, booked at `rate` EUR per USD: 900,00 EUR."""
    line = inv_svc.InvoiceLineIn("Prestation", 1, 100_000, 0)
    return inv_svc.issue_invoice(s, s.info["cid"], "2026-01-10", "2026-02-10", [line], currency="USD", rate=rate)


def _account_balance(s, code: str) -> int:
    acc = s.exec(select(Account).where(Account.code == code)).one()
    return sum(x.debit - x.credit for x in s.exec(select(Line).where(Line.account_id == acc.id)))


def test_payment_at_a_higher_rate_is_an_exchange_gain(s):
    inv = _usd_invoice(s)
    inv_svc.pay_invoice(s, inv.id, "2026-02-10", payment_rate=0.95)  # 1 000 USD = 950 EUR
    assert _account_balance(s, "766") == -5_000  # credit: gain of 50 EUR
    assert _account_balance(s, "512") == 95_000
    assert _account_balance(s, "411") == 0


def test_payment_at_a_lower_rate_is_an_exchange_loss(s):
    inv = _usd_invoice(s)
    inv_svc.pay_invoice(s, inv.id, "2026-02-10", payment_rate=0.85)  # 850 EUR
    assert _account_balance(s, "666") == 5_000  # debit: loss of 50 EUR
    assert _account_balance(s, "512") == 85_000
    assert _account_balance(s, "411") == 0


def test_payment_without_a_rate_books_no_difference(s):
    inv = _usd_invoice(s)
    inv_svc.pay_invoice(s, inv.id, "2026-02-10")
    assert _account_balance(s, "666") == 0 and _account_balance(s, "766") == 0
    assert _account_balance(s, "512") == 90_000


def test_payment_uses_the_rate_table_when_no_rate_is_given(s):
    inv = _usd_invoice(s)
    cur.set_rate(s, "USD", "2026-02-01", 0.95)  # EUR per USD
    inv_svc.pay_invoice(s, inv.id, "2026-02-10")
    assert _account_balance(s, "766") == -5_000


def test_year_start_reversal_restores_the_historical_cost(s):
    cur.set_rate(s, "USD", "2026-01-01", 1 / 1.1)
    inv = _usd_invoice(s, rate=1 / 1.1)
    cur.set_rate(s, "USD", "2026-12-31", 1 / 1.2)
    cur.revalue(s, "2026-12-31", "USD")
    assert _account_balance(s, "476") != 0
    assert cur.reverse_revaluations(s, "2027") == 1
    assert _account_balance(s, "476") == 0
    # back to the booked value: 1 000 USD at 1/1.10 EUR = 909,09 EUR
    assert _account_balance(s, "411") == 90_909
    assert inv.id is not None
