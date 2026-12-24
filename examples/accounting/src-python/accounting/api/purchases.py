"""Supplier invoices (achats): list, book, settle."""

from typing import Any, Optional

from pydantic import BaseModel
from sqlmodel import select

from accounting import db
from accounting.api.common import PageOpt, command, fail, paginate
from accounting.errors import LedgerError
from accounting.models import Contact, PurchaseInvoice
from accounting.services import purchases as service


class YearOpt(PageOpt):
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
    currency: str = "EUR"
    rate: float = 1.0


class PurchasePayIn(BaseModel):
    id: int
    date: str
    mode: str = "virement"


@command(perm="read")
def purchases(body: YearOpt) -> dict[str, Any]:
    """One page of supplier invoices (latest first)."""
    with db.session() as s:
        q = select(PurchaseInvoice).order_by(PurchaseInvoice.date.desc(), PurchaseInvoice.id.desc())
        if body.year:
            q = q.where(
                PurchaseInvoice.date >= f"{body.year}-01-01",
                PurchaseInvoice.date < f"{int(body.year) + 1}-01-01",
            )
        rows, total = paginate(s, q, body.page, body.size)
        names = {c.id: c.name for c in s.exec(select(Contact))}
        return {"rows": [{**p.model_dump(), "supplier": names.get(p.contact_id, "?")} for p in rows], "total": total}


@command(perm="write")
def purchase_create(body: PurchaseIn) -> dict[str, Any]:
    try:
        with db.write_lock, db.session() as s:
            p = service.create_purchase(
                s, body.contact_id, body.date, body.due, body.number, body.label,
                body.account_code, body.ht, body.vat_rate, body.currency, body.rate,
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
