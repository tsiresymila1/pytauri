"""Supplier invoices (achats): list, book, settle."""

from typing import Any, Optional

from pydantic import BaseModel
from sqlmodel import select

from accounting import db
from accounting.api.common import command, fail
from accounting.errors import LedgerError
from accounting.models import Contact, PurchaseInvoice
from accounting.services import purchases as service


class YearOpt(BaseModel):
    year: Optional[str] = None


class PurchaseIn(BaseModel):
    contact_id: int
    date: str
    due: str
    number: str
    label: str = ""
    account_code: str
    ht: int
    vat_rate: int = 20


class PurchasePayIn(BaseModel):
    id: int
    date: str
    mode: str = "virement"


@command(perm="read")
def purchases(body: YearOpt) -> list[dict[str, Any]]:
    with db.session() as s:
        q = select(PurchaseInvoice).order_by(PurchaseInvoice.date.desc(), PurchaseInvoice.id.desc())
        if body.year:
            q = q.where(
                PurchaseInvoice.date >= f"{body.year}-01-01",
                PurchaseInvoice.date < f"{int(body.year) + 1}-01-01",
            )
        names = {c.id: c.name for c in s.exec(select(Contact))}
        return [{**p.model_dump(), "supplier": names.get(p.contact_id, "?")} for p in s.exec(q)]


@command(perm="write")
def purchase_create(body: PurchaseIn) -> dict[str, Any]:
    try:
        with db.write_lock, db.session() as s:
            p = service.create_purchase(
                s, body.contact_id, body.date, body.due, body.number, body.label,
                body.account_code, body.ht, body.vat_rate,
            )
            return {"id": p.id, "number": p.number}
    except LedgerError as e:
        raise fail(e) from e


@command(perm="write")
def purchase_pay(body: PurchasePayIn) -> dict[str, Any]:
    try:
        with db.write_lock, db.session() as s:
            p = service.pay_purchase(s, body.id, body.date, body.mode)
            return {"id": p.id, "number": p.number}
    except LedgerError as e:
        raise fail(e) from e
