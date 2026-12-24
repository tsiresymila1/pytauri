"""Quotes (devis): list, create, status, turn into an invoice."""

from typing import Any

from pydantic import BaseModel
from sqlmodel import select

from accounting import db
from accounting.api.common import PageOpt, command, fail, paginate
from accounting.errors import LedgerError
from accounting.models import Contact, Quote, QuoteLine
from accounting.services import quotes as service
from accounting.services.quotes import QuoteLineIn


class QuoteLineModel(BaseModel):
    description: str
    quantity: int = 1
    unit_price: int
    vat_rate: int = 20


class QuoteIn(BaseModel):
    contact_id: int
    date: str
    valid_until: str
    lines: list[QuoteLineModel]
    currency: str = "EUR"
    rate: float = 1.0


class QuoteStatusIn(BaseModel):
    id: int
    status: str


class QuoteToInvoiceIn(BaseModel):
    id: int
    date: str
    due: str


@command(perm="read")
def quotes(body: PageOpt) -> dict[str, Any]:
    """One page of quotes (latest first), with their lines."""
    with db.session() as session:
        names = {c.id: c.name for c in session.exec(select(Contact))}
        rows, total = paginate(
            session, select(Quote).order_by(Quote.date.desc(), Quote.id.desc()), body.page, body.size
        )
        out = []
        for q in rows:
            lines = session.exec(
                select(QuoteLine)
                .where(QuoteLine.quote_id == q.id)
                .order_by(QuoteLine.id)
            )
            out.append(
                {
                    **q.model_dump(),
                    "contact": names.get(q.contact_id, "?"),
                    "lines": [x.model_dump() for x in lines],
                }
            )
        return {"rows": out, "total": total}


@command(perm="write")
def quote_create(body: QuoteIn) -> dict[str, Any]:
    try:
        with db.write_lock, db.session() as session:
            q = service.create_quote(
                session,
                body.contact_id,
                body.date,
                body.valid_until,
                [
                    QuoteLineIn(x.description, x.quantity, x.unit_price, x.vat_rate)
                    for x in body.lines
                ],
                body.currency,
                body.rate,
            )
            return {"id": q.id, "number": q.number}
    except LedgerError as e:
        raise fail(e) from e


@command(perm="write")
def quote_status(body: QuoteStatusIn) -> dict[str, Any]:
    try:
        with db.write_lock, db.session() as session:
            return service.set_status(session, body.id, body.status).model_dump()
    except LedgerError as e:
        raise fail(e) from e


@command(perm="write")
def quote_to_invoice(body: QuoteToInvoiceIn) -> dict[str, Any]:
    try:
        with db.write_lock, db.session() as session:
            inv = service.to_invoice(session, body.id, body.date, body.due)
            return {"id": inv.id, "number": inv.number}
    except LedgerError as e:
        raise fail(e) from e
