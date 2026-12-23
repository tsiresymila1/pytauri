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
    if invoice.kind == "credit":
        raise LedgerError(f"{invoice.number} is a credit note: nothing to collect")
    if invoice.credited:
        raise LedgerError(f"{invoice.number} is cancelled by a credit note")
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


def issue_credit_note(s: Session, invoice_id: int, date: str, reason: str) -> Invoice:
    """An avoir: cancels an unpaid invoice in full (VT journal: revenue and VAT reversed).

    A paid invoice needs a refund first, which is not modelled yet: refused.
    """
    check_date(date)
    original = s.get(Invoice, invoice_id)
    if original is None:
        raise LedgerError("unknown invoice")
    if original.kind == "credit":
        raise LedgerError("a credit note cannot be credited")
    if original.credited:
        raise LedgerError(f"{original.number} is already credited")
    if original.paid:
        raise LedgerError(
            f"{original.number} is paid: refund it before crediting (not supported yet)"
        )
    if date < original.date:
        raise LedgerError("the credit note is dated before the invoice")
    year = date[:4]
    count = s.exec(
        select(func.count())
        .select_from(Invoice)
        .where(Invoice.number.startswith(f"A{year}-"))
    ).one()
    number = f"A{year}-{count + 1:04d}"
    entry = post(
        s,
        date,
        f"Avoir {number} sur {original.number}"
        + (f" - {reason.strip()}" if reason.strip() else ""),
        [
            LineIn("706", debit=original.total_ht),
            *(
                [LineIn("44571", debit=original.total_vat)]
                if original.total_vat
                else []
            ),
            LineIn("411", credit=original.total_ttc),
        ],
        reference=number,
        journal="VT",
    )
    credit = Invoice(
        number=number,
        contact_id=original.contact_id,
        date=date,
        due=date,
        total_ht=original.total_ht,
        total_vat=original.total_vat,
        total_ttc=original.total_ttc,
        paid=True,  # nothing left to collect
        entry_id=entry.id,
        kind="credit",
        refers_to=original.id,
    )
    original.credited = True
    s.add(credit)
    s.add(original)
    s.flush()
    s.add_all(
        InvoiceLine(
            invoice_id=credit.id,
            description=line.description,
            quantity=line.quantity,
            unit_price=line.unit_price,
            vat_rate=line.vat_rate,
        )
        for line in s.exec(
            select(InvoiceLine).where(InvoiceLine.invoice_id == original.id)
        )
    )
    s.commit()
    return credit
