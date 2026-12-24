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

    if currency == settings_service.get_settings(s)["currency"] or currency not in settings_service.CURRENCIES:
        return ""
    if settings_service.get_settings(s)["multi_currency"] != "true":
        return ""
    return currency


def check_currency(s: Session, currency: str, rate: float) -> tuple[str, float]:
    """The company's book currency needs no rate; another currency needs its rate in book units per unit."""
    from accounting.services.currency import base_currency  # noqa: PLC0415

    book = base_currency(s)
    code = (currency or book).strip().upper()
    if len(code) != 3 or not code.isalpha():
        raise LedgerError(f"currency must be an ISO code (EUR, USD…), got {currency!r}")
    if code == book:
        return code, 1.0
    if rate <= 0:
        raise LedgerError(f"enter the {book} rate of {code} ({book} per unit)")
    return code, rate


def issue_invoice(
    s: Session,
    contact_id: int,
    date: str,
    due: str,
    lines: list[InvoiceLineIn],
    currency: str = "",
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
    currency, rate = check_currency(s, currency, rate)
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
    s: Session,
    invoice_id: int,
    date: str,
    mode: str = "virement",
    bank_code: str = "512",
    payment_rate: float | None = None,
) -> Invoice:
    """Record the payment of an invoice: bank / customer receivable, and the Payment (mode kept).

    For a foreign-currency invoice the bank receives the foreign amount at the payment rate
    (EUR per unit: `payment_rate`, else the rate table at `date`). The difference with the
    receivable booked at the invoice rate is an exchange gain (766) or loss (666).
    """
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
    bank = amount
    fx_part = 0
    lines = []
    if tag:
        from accounting.services import currency as cur_svc  # noqa: PLC0415

        # the foreign amount still open on the receivable, pro rata of the base amount
        if amount == invoice.total_ttc:
            fx_part = invoice.total_ttc_fx
        else:
            fx_part = round(invoice.total_ttc_fx * amount / invoice.total_ttc)
        rate_pay = payment_rate or cur_svc.book_per_unit(s, invoice.currency, date)
        if rate_pay:
            bank = round(fx_part * rate_pay)
    diff = bank - amount  # > 0: gain on the foreign receivable, < 0: loss
    lines.append(LineIn(bank_code, debit=bank))
    lines.append(LineIn("411", credit=amount, currency=tag, fx=fx_part if tag else 0))
    if diff > 0:
        lines.append(LineIn("766", credit=diff))
    elif diff < 0:
        lines.append(LineIn("666", debit=-diff))
    entry = post(
        s,
        date,
        f"Encaissement {invoice.number}",
        lines,
        reference=invoice.number,
        journal="BQ",
    )
    invoice.paid = True
    invoice.payment_entry_id = entry.id
    s.add(invoice)
    s.add(
        Payment(
            date=date,
            amount=bank,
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
