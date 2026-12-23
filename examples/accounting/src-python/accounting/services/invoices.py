"""Customer invoices: numbering, VAT totals, currency, and the entries booked by issuing, paying and crediting."""

from dataclasses import dataclass

from sqlmodel import Session, func, select

from accounting.errors import LedgerError, check_date
from accounting.models import Contact, Invoice, InvoiceLine, Payment
from accounting.services.journal import LineIn, post

MODES = ("virement", "cb", "cheque", "especes", "prelevement")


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
    unit_price: int  # cents, VAT excluded, in the invoice currency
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


def check_currency(currency: str, rate: float) -> tuple[str, float]:
    """EUR is the book currency; another currency needs its EUR rate (EUR per unit)."""
    code = (currency or "EUR").strip().upper()
    if len(code) != 3 or not code.isalpha():
        raise LedgerError(f"currency must be an ISO code (EUR, USD…), got {currency!r}")
    if code == "EUR":
        return code, 1.0
    if rate <= 0:
        raise LedgerError(f"enter the EUR rate of {code} (EUR per unit)")
    return code, rate


def issue_invoice(
    s: Session,
    contact_id: int,
    date: str,
    due: str,
    lines: list[InvoiceLineIn],
    currency: str = "EUR",
    rate: float = 1.0,
) -> Invoice:
    """Issue an invoice: stores it and books customer receivable / revenue / VAT in EUR."""
    check_date(date)
    check_date(due)
    if due < date:
        raise LedgerError("the due date is before the invoice date")
    if not lines:
        raise LedgerError("an invoice needs at least one line")
    contact = s.get(Contact, contact_id)
    if contact is None or not contact.is_customer:
        raise LedgerError("choose a customer")
    currency, rate = check_currency(currency, rate)
    ht_fx, vat_fx = invoice_totals(lines)
    ht = round(ht_fx * rate)
    vat = round(vat_fx * rate)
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
        currency=currency,
        rate=rate,
        total_ttc_fx=ht_fx + vat_fx,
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
    s: Session, invoice_id: int, date: str, mode: str = "virement", bank_code: str = "512"
) -> Invoice:
    """Record the payment of an invoice: bank / customer receivable, and the Payment (mode kept)."""
    check_date(date)
    if mode not in MODES:
        raise LedgerError(f"unknown payment mode {mode!r}")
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
    s.add(
        Payment(
            date=date,
            amount=invoice.total_ttc,
            direction="in",
            mode=mode,
            contact_id=invoice.contact_id,
            invoice_id=invoice.id,
            label=f"Encaissement {invoice.number}",
            entry_id=entry.id,
        )
    )
    s.commit()
    return invoice


def issue_credit_note(
    s: Session, invoice_id: int, date: str, reason: str, bank_code: str = "512"
) -> Invoice:
    """An avoir: cancels an invoice in full (VT journal: revenue and VAT reversed).

    If the invoice was paid, the money goes back to the customer: a refund (BQ journal)
    and a Payment "out" are booked too, so the customer's account nets to zero.
    """
    check_date(date)
    original = s.get(Invoice, invoice_id)
    if original is None:
        raise LedgerError("unknown invoice")
    if original.kind == "credit":
        raise LedgerError("a credit note cannot be credited")
    if original.credited:
        raise LedgerError(f"{original.number} is already credited")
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
    refund_entry_id = None
    if original.paid:
        refund = post(
            s,
            date,
            f"Remboursement avoir {number} ({original.number})",
            [LineIn("411", debit=original.total_ttc), LineIn(bank_code, credit=original.total_ttc)],
            reference=number,
            journal="BQ",
        )
        refund_entry_id = refund.id
        s.add(
            Payment(
                date=date,
                amount=original.total_ttc,
                direction="out",
                mode="virement",
                contact_id=original.contact_id,
                invoice_id=original.id,
                label=f"Remboursement {number}",
                entry_id=refund.id,
            )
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
        payment_entry_id=refund_entry_id,
        kind="credit",
        refers_to=original.id,
        currency=original.currency,
        rate=original.rate,
        total_ttc_fx=original.total_ttc_fx,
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
