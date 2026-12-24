import base64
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


def test_quote_currency_converts_on_invoice(s):
    from accounting.services import quotes as q_svc

    cid = customer(s)
    q = q_svc.create_quote(s, cid, "2026-02-01", "2026-03-01", [q_svc.QuoteLineIn("Dev", 1, 10000, 0)],
                           currency="GBP", rate=1.15)
    assert q.currency == "GBP" and q.total_ttc == 11500 and q.total_ttc_fx == 10000
    q_svc.set_status(s, q.id, "accepted")
    inv = q_svc.to_invoice(s, q.id, "2026-02-10", "2026-03-10")
    assert inv.currency == "GBP" and inv.total_ttc == 11500 and balance(s, "411") == 11500


def test_purchase_in_foreign_currency(s):
    sid = supplier(s)
    p = pur_svc.create_purchase(s, sid, "2026-02-01", "2026-03-01", "US-1", "Licence", "606", 10000, 0,
                                currency="USD", rate=0.5)
    assert p.total_ttc == 5000 and p.total_ttc_fx == 10000 and balance(s, "401") == -5000


def test_payslip_pdf_and_statement_csv_are_written(s, tmp_path, monkeypatch):
    from accounting.models import Company, Employee
    from accounting.services import pdf as pdf_svc
    from accounting.services import payroll as pay_svc

    e = Employee(name="Salarié D", employee_rate=10.0, employer_rate=30.0, withholding_rate=2.0)
    s.add(e); s.commit()
    slip = pay_svc.create_payslip(s, e.id, "2026-05", "2026-05-31", 150000)
    data = pdf_svc.payslip_pdf(slip, e, Company(id=1, name="Société"))
    assert data.startswith(b"%PDF")
    cid = customer(s)
    inv = inv_svc.issue_invoice(s, cid, "2026-02-01", "2026-03-01", [line(price=10000, vat=0)], currency="USD", rate=0.9)
    assert pdf_svc.render_invoice(s, inv.id).startswith(b"%PDF")


def test_partial_credit_then_pay_the_rest(s):
    cid = customer(s)
    inv = inv_svc.issue_invoice(s, cid, "2026-02-01", "2026-03-01", [line(price=10000, vat=0)])
    inv_svc.issue_credit_note(s, inv.id, "2026-02-05", "geste", [line(price=3000, vat=0)])
    assert balance(s, "411") == 7000
    assert inv_svc.remaining_ttc(s, inv) == 7000
    s.refresh(inv)
    assert not inv.credited
    # a full credit now needs the lines: the invoice is partly credited
    with pytest.raises(LedgerError):
        inv_svc.issue_credit_note(s, inv.id, "2026-02-06", "")
    inv_svc.pay_invoice(s, inv.id, "2026-02-10")
    assert balance(s, "411") == 0
    assert s.exec(select(Payment).where(Payment.direction == "in")).one().amount == 7000


def test_partial_credit_cannot_exceed_remaining(s):
    cid = customer(s)
    inv = inv_svc.issue_invoice(s, cid, "2026-02-01", "2026-03-01", [line(price=10000, vat=0)])
    with pytest.raises(LedgerError):
        inv_svc.issue_credit_note(s, inv.id, "2026-02-05", "", [line(price=10001, vat=0)])


def test_last_partial_credit_closes_the_invoice(s):
    cid = customer(s)
    inv = inv_svc.issue_invoice(s, cid, "2026-02-01", "2026-03-01", [line(price=10000, vat=0)])
    inv_svc.issue_credit_note(s, inv.id, "2026-02-05", "", [line(price=4000, vat=0)])
    inv_svc.issue_credit_note(s, inv.id, "2026-02-06", "", [line(price=6000, vat=0)])
    s.refresh(inv)
    assert inv.credited and balance(s, "411") == 0


def test_pagination_slices_and_counts(s):
    from sqlmodel import select as sel

    from accounting.api.common import paginate

    cid = customer(s)
    for _ in range(30):
        inv_svc.issue_invoice(s, cid, "2026-02-01", "2026-03-01", [line(price=100, vat=0)])
    rows, total = paginate(s, sel(Invoice).order_by(Invoice.id), 0, 25)
    assert total == 30 and len(rows) == 25
    rows, total = paginate(s, sel(Invoice).order_by(Invoice.id), 1, 25)
    assert total == 30 and len(rows) == 5


def _unwrap(fn):
    """The command body, without the role check (the tests have no signed-in user)."""
    while hasattr(fn, "__wrapped__"):
        fn = fn.__wrapped__
    return fn


def test_paged_commands_return_rows_and_totals(s):
    from accounting.api import invoices as api_inv
    from accounting.api import payments as api_pay
    from accounting.api.invoices import InvoicesOpt
    from accounting.api.payments import YearOpt as PayOpt

    cid = customer(s)
    for _ in range(27):
        inv_svc.issue_invoice(s, cid, "2026-02-01", "2026-03-01", [line(price=100, vat=0)])
    first = inv_svc.issue_invoice(s, cid, "2026-02-01", "2026-03-01", [line(price=500, vat=0)])
    inv_svc.issue_credit_note(s, first.id, "2026-02-05", "test", [line(price=500, vat=0)])
    invoices_cmd = _unwrap(api_inv.invoices)
    page = invoices_cmd(InvoicesOpt(year="2026", page=0, size=25))
    assert page["total"] == 29 and len(page["rows"]) == 25 and page["rows"][0]["lines"]
    last = invoices_cmd(InvoicesOpt(year="2026", page=1, size=25))
    assert len(last["rows"]) == 4
    credits = invoices_cmd(InvoicesOpt(year="2026", kind="credit"))
    assert credits["total"] == 1 and credits["rows"][0]["refers_number"] == first.number
    pay_cmd = _unwrap(api_pay.payments)
    pays = pay_cmd(PayOpt(year="2026"))
    assert pays["rows"] == [] and pays["in_total"] == 0 and pays["out_total"] == 0


def test_dashboard_monthly_counts_revenue_by_month(s):
    from accounting.api import reports as api_rep
    from accounting.api.reports import Year

    cid = customer(s)
    inv_svc.issue_invoice(s, cid, "2026-02-01", "2026-03-01", [line(price=10000, vat=0)])
    inv_svc.issue_invoice(s, cid, "2026-05-01", "2026-06-01", [line(price=2500, vat=0)])
    months = _unwrap(api_rep.dashboard_monthly)(Year(year="2026"))
    assert months[1]["revenue"] == 10000 and months[4]["revenue"] == 2500
    assert sum(m["expense"] for m in months) == 0


def test_print_pdf_uses_lp_with_the_chosen_printer(tmp_path, monkeypatch):
    import subprocess

    from accounting.services import printing

    if printing.sys.platform == "win32":
        pytest.skip("lp is for macOS and Linux")
    doc = tmp_path / "facture.pdf"
    doc.write_bytes(b"%PDF-1.4")
    calls = []

    def fake_run(cmd, **kw):
        calls.append(cmd)
        return subprocess.CompletedProcess(cmd, 0, "", "")

    monkeypatch.setattr(printing.subprocess, "run", fake_run)
    printing.print_pdf(doc, "Xerox_A4")
    assert calls == [["lp", "-d", "Xerox_A4", str(doc)]]
    printing.print_pdf(doc, None)
    assert calls[-1] == ["lp", str(doc)]


TINY_PNG = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII="


def test_invoice_pdf_with_logo(s):
    from accounting.models import Company
    from accounting.services import pdf as pdf_svc
    from accounting.services.documents import decode_data_url

    s.add(Company(id=1, name="Société", logo=decode_data_url(TINY_PNG, ("image/png",))))
    s.commit()
    cid = customer(s)
    inv = inv_svc.issue_invoice(s, cid, "2026-02-01", "2026-03-01", [line(price=100, vat=0)])
    assert pdf_svc.render_invoice(s, inv.id).startswith(b"%PDF")


def test_logo_must_be_png_or_jpeg_and_documents_are_stored(tmp_path, monkeypatch):
    from accounting.services import documents as docs
    from accounting.errors import LedgerError

    with pytest.raises(LedgerError):
        docs.decode_data_url("data:image/gif;base64,R0lGOD", docs.IMAGE_TYPES)
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: tmp_path))
    import base64

    stored = docs.save_supporting_document(base64.b64encode(b"%PDF-1.4 facture").decode(), "../scan facture.pdf", "2026-04-02")
    assert stored.is_file() and stored.parent.name == "2026" and "scan_facture.pdf" in stored.name
    with pytest.raises(LedgerError):
        docs.save_supporting_document(base64.b64encode(b"x").decode(), "virus.exe", "2026-04-02")


def test_backup_then_restore_applies_at_next_start(s, tmp_path, monkeypatch):
    import io
    import zipfile

    from accounting.api import backup as api_backup

    monkeypatch.setattr(Path, "home", classmethod(lambda cls: tmp_path))
    monkeypatch.setattr(api_backup, "BACKUP_DIR", tmp_path / "sauvegardes")
    monkeypatch.setattr(api_backup, "DOCS", tmp_path / "Documents" / "Accounting" / "justificatifs")
    api_backup.DOCS.mkdir(parents=True)
    (api_backup.DOCS / "2026").mkdir()
    (api_backup.DOCS / "2026" / "scan.pdf").write_bytes(b"%PDF scan")
    s.add(Contact(name="Avant sauvegarde", is_customer=True)); s.commit()
    path = Path(_unwrap(api_backup.backup_create)())
    assert path.is_file()
    names = zipfile.ZipFile(path).namelist()
    assert "accounting.sqlite" in names and "justificatifs/2026/scan.pdf" in names
    # the data changes after the backup, then the backup is restored: it applies at next start
    s.add(Contact(name="Après sauvegarde", is_customer=True)); s.commit()
    _unwrap(api_backup.backup_restore)(api_backup.RestoreIn(data=base64.b64encode(path.read_bytes()).decode()))
    assert db.pending_restore_path().is_file()
    db.init(db._path)  # the next start
    with db.session() as fresh:
        names_in_db = {c.name for c in fresh.exec(select(Contact))}
    assert "Avant sauvegarde" in names_in_db and "Après sauvegarde" not in names_in_db
