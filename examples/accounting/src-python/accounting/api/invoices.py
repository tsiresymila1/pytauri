"""Customer invoices: list, issue, pay, PDF."""

from pathlib import Path
from typing import Any, Optional

from pydantic import BaseModel
from sqlmodel import select

from accounting import db
from accounting.api.common import PageOpt, command, fail, paginate
from accounting.errors import LedgerError
from accounting.models import Contact, Invoice, InvoiceLine
from accounting.services import invoices as service
from accounting.services import pdf
from accounting.services.invoices import InvoiceLineIn


class YearOpt(BaseModel):
    year: Optional[str] = None


class InvoicesOpt(PageOpt):
    year: Optional[str] = None
    kind: Optional[str] = None


class InvoiceLineModel(BaseModel):
    description: str
    quantity: int = 1
    unit_price: int
    vat_rate: int = 20


class InvoiceIn(BaseModel):
    contact_id: int
    date: str
    due: str
    lines: list[InvoiceLineModel]
    currency: str = ""
    rate: float = 1.0


class InvoiceRef(BaseModel):
    """An invoice by its id (PDF, preview)."""

    id: int


class PayIn(BaseModel):
    id: int
    date: str
    mode: str = "virement"
    payment_rate: Optional[float] = None
    """EUR per unit of the invoice currency on the payment day (foreign invoices only)."""


@command(perm="read")
def invoices(body: InvoicesOpt) -> dict[str, Any]:
    """One page of invoices (or credit notes with kind="credit"), with their lines."""
    with db.session() as s:
        q = select(Invoice).order_by(Invoice.date.desc(), Invoice.id.desc())
        if body.year:
            q = q.where(
                Invoice.date >= f"{body.year}-01-01",
                Invoice.date < f"{int(body.year) + 1}-01-01",
            )
        if body.kind in ("invoice", "credit"):
            q = q.where(Invoice.kind == body.kind)
        rows, total = paginate(s, q, body.page, body.size)
        names = {c.id: c.name for c in s.exec(select(Contact))}
        numbers = dict(s.exec(select(Invoice.id, Invoice.number)).all())
        out = []
        for inv in rows:
            lines = list(
                s.exec(
                    select(InvoiceLine)
                    .where(InvoiceLine.invoice_id == inv.id)
                    .order_by(InvoiceLine.id)
                )
            )
            out.append(
                {
                    **inv.model_dump(),
                    "contact": names.get(inv.contact_id, "?"),
                    "refers_number": numbers.get(inv.refers_to) if inv.refers_to else None,
                    "lines": [ln.model_dump() for ln in lines],
                }
            )
        return {"rows": out, "total": total}


@command(perm="write")
def invoice_issue(body: InvoiceIn) -> dict[str, Any]:
    try:
        with db.write_lock, db.session() as s:
            inv = service.issue_invoice(
                s,
                body.contact_id,
                body.date,
                body.due,
                [
                    InvoiceLineIn(
                        ln.description, ln.quantity, ln.unit_price, ln.vat_rate
                    )
                    for ln in body.lines
                ],
                body.currency,
                body.rate,
            )
            return {"id": inv.id, "number": inv.number}
    except LedgerError as e:
        raise fail(e) from e


@command(perm="write")
def invoice_pay(body: PayIn) -> dict[str, Any]:
    try:
        with db.write_lock, db.session() as s:
            inv = service.pay_invoice(s, body.id, body.date, body.mode, payment_rate=body.payment_rate)
            return {"id": inv.id, "number": inv.number}
    except LedgerError as e:
        raise fail(e) from e


@command(perm="read")
def invoice_pdf(body: InvoiceRef) -> str:
    """Write the invoice as a PDF in ~/Documents/Accounting/invoices and return its path."""
    with db.session() as session:
        inv = session.get(Invoice, body.id)
        if inv is None:
            raise fail(LedgerError("unknown invoice"))
        number = inv.number
        try:
            data = pdf.render_invoice(session, body.id)
        except LedgerError as e:
            raise fail(e) from e
    out_dir = Path.home() / "Documents" / "Accounting" / "invoices"
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{number}.pdf"
    path.write_bytes(data)
    return str(path)


@command(perm="read")
def invoice_preview(body: InvoiceRef) -> str:
    """The invoice PDF as base64, for the preview dialog."""
    import base64  # noqa: PLC0415

    with db.session() as session:
        try:
            return base64.b64encode(pdf.render_invoice(session, body.id)).decode(
                "ascii"
            )
        except LedgerError as e:
            raise fail(e) from e


class CreditIn(BaseModel):
    id: int
    date: str
    reason: str = ""
    lines: Optional[list[InvoiceLineModel]] = None
    """None: cancel the invoice in full. Lines: a partial credit (in the invoice's currency)."""


@command(perm="write")
def invoice_credit(body: CreditIn) -> dict[str, Any]:
    """Issue a credit note (avoir) cancelling the invoice in full."""
    try:
        with db.write_lock, db.session() as session:
            lines = (
                None
                if body.lines is None
                else [
                    InvoiceLineIn(ln.description, ln.quantity, ln.unit_price, ln.vat_rate)
                    for ln in body.lines
                ]
            )
            credit = service.issue_credit_note(session, body.id, body.date, body.reason, lines)
            return {"id": credit.id, "number": credit.number}
    except LedgerError as e:
        raise fail(e) from e
