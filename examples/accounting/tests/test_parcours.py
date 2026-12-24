"""The whole path an accountant takes, through the same commands the screens call:
company, customer, supplier, invoice, payment, credit note, PDF, statement."""

from pathlib import Path

import pytest

from accounting import db
from accounting.api import invoices as api_inv
from accounting.api import reference as api_ref
from accounting.api import statements as api_st
from accounting.api.invoices import InvoiceIn, InvoiceLineModel, InvoiceRef, PayIn
from accounting.api.reference import CompanyIn, ContactIn


def raw(fn):
    while hasattr(fn, "__wrapped__"):
        fn = fn.__wrapped__
    return fn


@pytest.fixture(autouse=True)
def database(tmp_path: Path, monkeypatch):
    db.init(tmp_path / "parcours.db")
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: tmp_path))  # PDFs go to tmp
    yield


def test_full_path_from_empty_database():
    company = raw(api_ref.company_save)(CompanyIn(name="Mon entreprise", address="1 rue X", siret="12345678900011",
                                                  iban="FR76 0000"))
    assert company
    client = raw(api_ref.contact_save)(ContactIn(name="Client Dupont", is_customer=True))
    supplier = raw(api_ref.contact_save)(ContactIn(name="Fournisseur Martin", is_customer=False, is_supplier=True))
    assert supplier["is_supplier"]
    cid = client["id"]
    inv = raw(api_inv.invoice_issue)(InvoiceIn(contact_id=cid, date="2026-02-01", due="2026-03-01",
                                               lines=[InvoiceLineModel(description="Conseil", quantity=2,
                                                                       unit_price=50000, vat_rate=20)]))
    assert inv["number"].startswith("F2026-")
    pdf_path = raw(api_inv.invoice_pdf)(InvoiceRef(id=inv["id"]))
    assert Path(pdf_path).read_bytes().startswith(b"%PDF")
    raw(api_inv.invoice_pay)(PayIn(id=inv["id"], date="2026-02-10", mode="virement"))
    csv_path = raw(api_st.statement_csv)(api_st.StatementIn(contact_id=cid, year="2026"))
    assert Path(csv_path).read_text(encoding="utf-8-sig").count("\n") >= 3  # header + invoice + payment
    credit = raw(api_inv.invoice_credit)(api_inv.CreditIn(id=inv["id"], date="2026-02-20", reason="test"))
    assert credit["number"].startswith("A2026-")
