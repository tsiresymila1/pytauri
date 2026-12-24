"""Quotes (devis): created, accepted or refused, then turned into an invoice."""

from dataclasses import dataclass

from sqlmodel import Session, func, select

from accounting.errors import LedgerError, check_date
from accounting.models import Contact, Invoice, Quote, QuoteLine
from accounting.services.invoices import InvoiceLineIn, check_currency, invoice_totals, issue_invoice

STATUSES = ("draft", "sent", "accepted", "refused", "invoiced")


@dataclass
class QuoteLineIn:
    description: str
    quantity: int
    unit_price: int
    vat_rate: int = 20


def create_quote(
    s: Session,
    contact_id: int,
    date: str,
    valid_until: str,
    lines: list[QuoteLineIn],
    currency: str = "EUR",
    rate: float = 1.0,
) -> Quote:
    check_date(date)
    check_date(valid_until)
    if valid_until < date:
        raise LedgerError("the quote expires before its date")
    contact = s.get(Contact, contact_id)
    if contact is None or not contact.is_customer:
        raise LedgerError("choose a customer")
    if not lines:
        raise LedgerError("a quote needs at least one line")
    currency, rate = check_currency(currency, rate)
    ht_fx, vat_fx = invoice_totals(
        [
            InvoiceLineIn(x.description, x.quantity, x.unit_price, x.vat_rate)
            for x in lines
        ]
    )
    ht, vat = round(ht_fx * rate), round(vat_fx * rate)
    year = date[:4]
    count = s.exec(
        select(func.count())
        .select_from(Quote)
        .where(Quote.number.startswith(f"D{year}-"))
    ).one()
    quote = Quote(
        number=f"D{year}-{count + 1:04d}",
        contact_id=contact_id,
        date=date,
        valid_until=valid_until,
        total_ht=ht,
        total_vat=vat,
        total_ttc=ht + vat,
        currency=currency,
        rate=rate,
        total_ttc_fx=ht_fx + vat_fx,
    )
    s.add(quote)
    s.flush()
    s.add_all(
        QuoteLine(
            quote_id=quote.id,
            description=x.description.strip(),
            quantity=x.quantity,
            unit_price=x.unit_price,
            vat_rate=x.vat_rate,
        )
        for x in lines
    )
    s.commit()
    return quote


def set_status(s: Session, quote_id: int, status: str) -> Quote:
    quote = s.get(Quote, quote_id)
    if quote is None:
        raise LedgerError("unknown quote")
    if quote.status == "invoiced":
        raise LedgerError(f"{quote.number} is already invoiced")
    if status not in ("sent", "accepted", "refused"):
        raise LedgerError(f"a quote cannot be set to {status}")
    quote.status = status
    s.add(quote)
    s.commit()
    return quote


def to_invoice(s: Session, quote_id: int, date: str, due: str) -> Invoice:
    """Turn an accepted quote into an invoice (its lines are copied, the entries are booked)."""
    quote = s.get(Quote, quote_id)
    if quote is None:
        raise LedgerError("unknown quote")
    if quote.status == "invoiced":
        raise LedgerError(f"{quote.number} is already invoiced")
    if quote.status != "accepted":
        raise LedgerError(f"{quote.number} must be accepted before it is invoiced")
    lines = s.exec(
        select(QuoteLine).where(QuoteLine.quote_id == quote.id).order_by(QuoteLine.id)
    ).all()
    invoice = issue_invoice(
        s,
        quote.contact_id,
        date,
        due,
        [
            InvoiceLineIn(x.description, x.quantity, x.unit_price, x.vat_rate)
            for x in lines
        ],
        quote.currency,
        quote.rate,
    )
    quote.status = "invoiced"
    quote.invoice_id = invoice.id
    s.add(quote)
    s.commit()
    return invoice
