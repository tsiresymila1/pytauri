"""The accounting rules: balanced entries, settlements, refunds, currency, statements, cash plan.

Run: PYTHONPATH=src-python uv run --with pytest --with sqlmodel --with pydantic --with anyio --with fpdf2 python -m pytest tests -q
"""

from pathlib import Path

import pytest
from sqlmodel import select

from accounting import db
from accounting.errors import LedgerError
from accounting.models import Account, Contact, Invoice, Line, Payment, Product
from accounting.services import invoices as inv_svc
from accounting.services import purchases as pur_svc
from accounting.services import statements as st_svc
from accounting.services import treasury as tr_svc
from accounting.services.journal import LineIn, post


@pytest.fixture()
def s(tmp_path: Path):
    db.init(tmp_path / "test.db")
    with db.session() as session:
        yield session


def balance(s, code: str) -> int:
    acc = s.exec(select(Account).where(Account.code == code)).one()
    lines = s.exec(select(Line).where(Line.account_id == acc.id)).all()
    return sum(ln.debit - ln.credit for ln in lines)


def customer(s, name="Client A") -> int:
    c = Contact(name=name, is_customer=True)
    s.add(c); s.commit(); return c.id


def supplier(s, name="Fournisseur B") -> int:
    c = Contact(name=name, is_customer=False, is_supplier=True)
    s.add(c); s.commit(); return c.id


def line(desc="Prestation", qty=1, price=10000, vat=20):
    return inv_svc.InvoiceLineIn(desc, qty, price, vat)


def test_unbalanced_entry_refused(s):
    with pytest.raises(LedgerError):
        post(s, "2026-01-05", "x", [LineIn("411", debit=100), LineIn("706", credit=90)])


def test_invoice_then_payment_clears_receivable(s):
    cid = customer(s)
    inv = inv_svc.issue_invoice(s, cid, "2026-02-01", "2026-03-01", [line()])
    assert inv.total_ttc == 12000 and inv.total_vat == 2000
    assert balance(s, "411") == 12000
    inv_svc.pay_invoice(s, inv.id, "2026-02-10", mode="cb")
    assert balance(s, "411") == 0
    pay = s.exec(select(Payment)).one()
    assert (pay.direction, pay.mode, pay.amount) == ("in", "cb", 12000)


def test_credit_note_on_paid_invoice_refunds_and_nets_to_zero(s):
    cid = customer(s)
    inv = inv_svc.issue_invoice(s, cid, "2026-02-01", "2026-03-01", [line()])
    inv_svc.pay_invoice(s, inv.id, "2026-02-10")
    inv_svc.issue_credit_note(s, inv.id, "2026-02-20", "erreur")
    assert balance(s, "411") == 0
    assert balance(s, "512") == 0  # received, then refunded
    outs = s.exec(select(Payment).where(Payment.direction == "out")).all()
    assert len(outs) == 1 and outs[0].amount == 12000


def test_credit_note_on_unpaid_invoice(s):
    cid = customer(s)
    inv = inv_svc.issue_invoice(s, cid, "2026-02-01", "2026-03-01", [line()])
    inv_svc.issue_credit_note(s, inv.id, "2026-02-20", "")
    assert balance(s, "411") == 0
    assert s.exec(select(Invoice).where(Invoice.kind == "credit")).one().paid


def test_foreign_currency_booked_in_eur(s):
    cid = customer(s)
    inv = inv_svc.issue_invoice(s, cid, "2026-02-01", "2026-03-01", [line(price=10000, vat=0)],
                                currency="usd", rate=0.92)
    assert inv.currency == "USD" and inv.total_ttc == 9200 and inv.total_ttc_fx == 10000
    assert balance(s, "411") == 9200


def test_foreign_currency_needs_rate(s):
    cid = customer(s)
    with pytest.raises(LedgerError):
        inv_svc.issue_invoice(s, cid, "2026-02-01", "2026-03-01", [line()], currency="USD", rate=0)


def test_supplier_invoice_and_payment(s):
    sid = supplier(s)
    pur = pur_svc.create_purchase(s, sid, "2026-02-01", "2026-03-01", "FR-9", "Fournitures", "606", 5000, 20)
    assert pur.total_ttc == 6000
    assert balance(s, "401") == -6000 and balance(s, "44566") == 1000
    pur_svc.pay_purchase(s, pur.id, "2026-02-15", mode="cheque")
    assert balance(s, "401") == 0 and balance(s, "512") == -6000
    assert s.exec(select(Payment)).one().direction == "out"


def test_purchase_needs_expense_account(s):
    sid = supplier(s)
    with pytest.raises(LedgerError):
        pur_svc.create_purchase(s, sid, "2026-02-01", "2026-03-01", "X", "", "706", 5000)


def test_statement_running_balance(s):
    cid = customer(s)
    inv = inv_svc.issue_invoice(s, cid, "2026-02-01", "2026-03-01", [line()])
    inv_svc.pay_invoice(s, inv.id, "2026-02-10")
    st = st_svc.statement(s, cid, "2026")
    assert [r["balance"] for r in st["rows"]] == [12000, 0]


def test_product_is_plain_catalogue_row(s):
    s.add(Product(code="P1", label="Heure de conseil", unit_price=8000, vat_rate=20))
    s.commit()
    assert s.exec(select(Product)).one().unit == "unité"


def test_treasury_forecast_counts_open_items(s):
    cid = customer(s)
    sid = supplier(s)
    inv_svc.issue_invoice(s, cid, "2026-06-01", "2026-06-15", [line(price=10000, vat=0)])
    pur_svc.create_purchase(s, sid, "2026-06-01", "2026-07-10", "F1", "", "606", 3000, 0)
    fc = tr_svc.forecast(s, "2026-06-20", months=3)
    assert fc["months"][0]["in"] == 10000  # overdue receivable lands in the current month
    assert fc["months"][1]["out"] == 3000
    assert fc["months"][2]["end"] == 7000


def test_payslip_books_and_settles_to_zero(s):
    from accounting.models import Employee
    from accounting.services import payroll as pay_svc

    e = Employee(name="Salarié C", employee_rate=20.0, employer_rate=40.0, withholding_rate=5.0)
    s.add(e); s.commit()
    slip = pay_svc.create_payslip(s, e.id, "2026-03", "2026-03-31", 200000)
    assert (slip.employee_charges, slip.employer_charges, slip.withholding, slip.net) == (40000, 80000, 10000, 150000)
    assert balance(s, "641") == 200000 and balance(s, "645") == 80000
    pay_svc.pay_payslip(s, slip.id, "2026-04-05")
    assert balance(s, "421") == 0 and balance(s, "431") == 0 and balance(s, "4421") == 0
    assert balance(s, "512") == -(150000 + 40000 + 80000 + 10000)
