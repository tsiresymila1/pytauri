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


def credited_ttc(s: Session, invoice: Invoice) -> int:
    """What credit notes already cancelled on this invoice (cents, TTC)."""
    total = s.exec(
        select(func.coalesce(func.sum(Invoice.total_ttc), 0)).where(
            Invoice.refers_to == invoice.id, Invoice.kind == "credit"
        )
    ).one()
    return int(total)


def remaining_ttc(s: Session, invoice: Invoice) -> int:
    """What is still owed on the invoice: its TTC less the credit notes on it."""
    return invoice.total_ttc - credited_ttc(s, invoice)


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


def _fx_tag(s: Session, currency: str) -> str:
    """The currency to tag a receivable line with: a managed foreign currency, if multi-currency is on."""
    from accounting.services import settings as settings_service  # noqa: PLC0415

    if currency == "EUR" or currency not in settings_service.CURRENCIES:
        return ""
    if settings_service.get_settings(s)["multi_currency"] != "true":
        return ""
    return currency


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
    ttc_fx = ht_fx + vat_fx
    tag = _fx_tag(s, currency)
    number = next_invoice_number(s, date[:4])
    entry = post(
        s,
        date,
        f"Facture {number} - {contact.name}",
        [
            LineIn("411", debit=ttc, currency=tag, fx=ttc_fx if tag else 0),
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
    amount = remaining_ttc(s, invoice)
    if amount <= 0:
        raise LedgerError(f"{invoice.number} is fully credited: nothing to collect")
    tag = _fx_tag(s, invoice.currency)
    entry = post(
        s,
        date,
        f"Encaissement {invoice.number}",
        [
            LineIn(bank_code, debit=amount),
            LineIn(
                "411",
                credit=amount,
                currency=tag,
                fx=round(amount / invoice.rate) if tag else 0,
            ),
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
            amount=amount,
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
    s: Session,
    invoice_id: int,
    date: str,
    reason: str,
    lines: list[InvoiceLineIn] | None = None,
    bank_code: str = "512",
) -> Invoice:
    """An avoir: cancels an invoice in full, or in part when `lines` are given.

    Full cancellation (no lines) is only for an invoice not credited yet. A partial credit
    takes lines in the invoice's currency, at its rate. The VT journal reverses revenue and
    VAT. If the invoice was paid, the money goes back: a refund (BQ) and a Payment "out".
    The invoice is closed as credited once the credit notes cover all of it.
    """
    check_date(date)
    original = s.get(Invoice, invoice_id)
    if original is None:
        raise LedgerError("unknown invoice")
    if original.kind == "credit":
        raise LedgerError("a credit note cannot be credited")
    if original.credited:
        raise LedgerError(f"{original.number} is already fully credited")
    if date < original.date:
        raise LedgerError("the credit note is dated before the invoice")
    already = credited_ttc(s, original)
    if lines is None:
        if already:
            raise LedgerError(f"{original.number} is partly credited: give the lines to credit")
        ht, vat = original.total_ht, original.total_vat
        fx_ttc = original.total_ttc_fx
        source_lines = list(
            s.exec(select(InvoiceLine).where(InvoiceLine.invoice_id == original.id))
        )
    else:
        if not lines:
            raise LedgerError("a credit note needs at least one line")
        ht_fx, vat_fx = invoice_totals(lines)
        ht = round(ht_fx * original.rate)
        vat = round(vat_fx * original.rate)
        fx_ttc = ht_fx + vat_fx
        source_lines = lines
    ttc = ht + vat
    if ttc <= 0:
        raise LedgerError("the credit note amount must be positive")
    remaining = original.total_ttc - already
    if ttc > remaining:
        raise LedgerError(
            f"the credit note ({ttc / 100:.2f}) is more than what remains on {original.number} "
            f"({remaining / 100:.2f})"
        )
    year = date[:4]
    count = s.exec(
        select(func.count())
        .select_from(Invoice)
        .where(Invoice.number.startswith(f"A{year}-"))
    ).one()
    number = f"A{year}-{count + 1:04d}"
    ctag = _fx_tag(s, original.currency)
    entry = post(
        s,
        date,
        f"Avoir {number} sur {original.number}"
        + (f" - {reason.strip()}" if reason.strip() else ""),
        [
            LineIn("706", debit=ht),
            *([LineIn("44571", debit=vat)] if vat else []),
            LineIn("411", credit=ttc, currency=ctag, fx=fx_ttc if ctag else 0),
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
            [
                LineIn("411", debit=ttc, currency=ctag, fx=fx_ttc if ctag else 0),
                LineIn(bank_code, credit=ttc),
            ],
            reference=number,
            journal="BQ",
        )
        refund_entry_id = refund.id
        s.add(
            Payment(
                date=date,
                amount=ttc,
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
        total_ht=ht,
        total_vat=vat,
        total_ttc=ttc,
        paid=True,  # nothing left to collect
        entry_id=entry.id,
        payment_entry_id=refund_entry_id,
        kind="credit",
        refers_to=original.id,
        currency=original.currency,
        rate=original.rate,
        total_ttc_fx=fx_ttc,
    )
    s.add(credit)
    s.flush()
    if lines is None:
        s.add_all(
            InvoiceLine(
                invoice_id=credit.id,
                description=line.description,
                quantity=line.quantity,
                unit_price=line.unit_price,
                vat_rate=line.vat_rate,
            )
            for line in source_lines
        )
    else:
        s.add_all(
            InvoiceLine(
                invoice_id=credit.id,
                description=line.description.strip(),
                quantity=line.quantity,
                unit_price=line.unit_price,
                vat_rate=line.vat_rate,
            )
            for line in lines
        )
    original.credited = already + ttc == original.total_ttc
    s.add(original)
    s.commit()
    return credit
