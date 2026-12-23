"""Customer invoices: numbering, VAT totals, the entries booked by issuing and paying."""

from dataclasses import dataclass

from sqlmodel import Session, func, select

from accounting.errors import LedgerError, check_date
from accounting.models import Contact, Invoice, InvoiceLine
from accounting.services.journal import LineIn, post


def next_invoice_number(s: Session, year: str) -> str:
    count = s.exec(
        select(func.count())
        .select_from(Invoice)
        .where(Invoice.number.startswith(f"F{year}-"))
    ).one()
    return f"F{year}-{count + 1:04d}"


@dataclass
class InvoiceLineIn:
    description: str
    quantity: int
    unit_price: int  # cents, VAT excluded
    vat_rate: int = 20


def invoice_totals(lines: list[InvoiceLineIn]) -> tuple[int, int]:
    ht = vat = 0
    for line in lines:
        if line.quantity <= 0 or line.unit_price < 0 or not 0 <= line.vat_rate <= 100:
            raise LedgerError(f"invalid line: {line.description!r}")
        amount = line.quantity * line.unit_price
        ht += amount
        vat += round(amount * line.vat_rate / 100)
    return ht, vat


def issue_invoice(
    s: Session, contact_id: int, date: str, due: str, lines: list[InvoiceLineIn]
) -> Invoice:
    """Issue an invoice: stores it and books customer receivable / revenue / VAT."""
    check_date(date)
    check_date(due)
    if due < date:
        raise LedgerError("the due date is before the invoice date")
    if not lines:
        raise LedgerError("an invoice needs at least one line")
    contact = s.get(Contact, contact_id)
    if contact is None or not contact.is_customer:
        raise LedgerError("choose a customer")
    ht, vat = invoice_totals(lines)
    ttc = ht + vat
    number = next_invoice_number(s, date[:4])
    entry = post(
        s,
        date,
        f"Facture {number} - {contact.name}",
        [
            LineIn("411", debit=ttc),
            LineIn("706", credit=ht),
            *([LineIn("44571", credit=vat)] if vat else []),
        ],
        reference=number,
        journal="VT",
    )
    invoice = Invoice(
        number=number,
        contact_id=contact_id,
        date=date,
        due=due,
        total_ht=ht,
        total_vat=vat,
        total_ttc=ttc,
        entry_id=entry.id,
    )
    s.add(invoice)
    s.flush()
    s.add_all(
        InvoiceLine(
            invoice_id=invoice.id,
            description=line.description.strip(),
            quantity=line.quantity,
            unit_price=line.unit_price,
            vat_rate=line.vat_rate,
        )
        for line in lines
    )
    s.commit()
    return invoice


def pay_invoice(
    s: Session, invoice_id: int, date: str, bank_code: str = "512"
) -> Invoice:
    """Record the payment of an invoice: bank / customer receivable."""
    check_date(date)
    invoice = s.get(Invoice, invoice_id)
    if invoice is None:
        raise LedgerError("unknown invoice")
    if invoice.paid:
        raise LedgerError(f"{invoice.number} is already paid")
    entry = post(
        s,
        date,
        f"Encaissement {invoice.number}",
        [
            LineIn(bank_code, debit=invoice.total_ttc),
            LineIn("411", credit=invoice.total_ttc),
        ],
        reference=invoice.number,
        journal="BQ",
    )
    invoice.paid = True
    invoice.payment_entry_id = entry.id
    s.add(invoice)
    s.commit()
    return invoice
