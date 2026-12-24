"""Supplier invoices (achats): booked on the AC journal, settled on the BQ journal."""

from sqlmodel import Session, select

from accounting.errors import LedgerError, check_date
from accounting.models import Account, Contact, Payment, PurchaseInvoice
from accounting.services.invoices import MODES, _fx_tag, check_currency
from accounting.services.journal import LineIn, post


def create_purchase(
    s: Session,
    contact_id: int,
    date: str,
    due: str,
    number: str,
    label: str,
    account_code: str,
    ht: int,
    vat_rate: int = 20,
    currency: str = "EUR",
    rate: float = 1.0,
) -> PurchaseInvoice:
    """Book a supplier invoice: expense (or asset) / deductible VAT / supplier (401).

    `ht` is in the invoice currency; the books take it in EUR at `rate`.
    """
    check_date(date)
    check_date(due)
    if due < date:
        raise LedgerError("the due date is before the invoice date")
    if not number.strip():
        raise LedgerError("enter the supplier's invoice number")
    if ht <= 0:
        raise LedgerError("the amount must be positive")
    if not 0 <= vat_rate <= 100:
        raise LedgerError("invalid VAT rate")
    currency, rate = check_currency(currency, rate)
    contact = s.get(Contact, contact_id)
    if contact is None or not contact.is_supplier:
        raise LedgerError("choose a supplier")
    account = s.exec(select(Account).where(Account.code == account_code)).first()
    if account is None or account.kind not in ("expense", "asset"):
        raise LedgerError("choose an expense or asset account")
    ht_fx = ht
    vat_fx = round(ht_fx * vat_rate / 100)
    ht = round(ht_fx * rate)
    vat = round(vat_fx * rate)
    ttc = ht + vat
    ttc_fx = ht_fx + vat_fx
    ptag = _fx_tag(s, currency)
    entry = post(
        s,
        date,
        f"Achat {number.strip()} - {contact.name}",
        [
            LineIn(account_code, debit=ht),
            *([LineIn("44566", debit=vat)] if vat else []),
            LineIn("401", credit=ttc, currency=ptag, fx=ttc_fx if ptag else 0),
        ],
        reference=number.strip(),
        journal="AC",
    )
    purchase = PurchaseInvoice(
        number=number.strip(),
        contact_id=contact_id,
        date=date,
        due=due,
        label=label.strip() or account.name,
        account_code=account_code,
        total_ht=ht,
        total_vat=vat,
        total_ttc=ttc,
        entry_id=entry.id,
        currency=currency,
        rate=rate,
        total_ttc_fx=ht_fx + vat_fx,
    )
    s.add(purchase)
    s.commit()
    return purchase


def pay_purchase(
    s: Session, purchase_id: int, date: str, mode: str = "virement", bank_code: str = "512"
) -> PurchaseInvoice:
    """Settle a supplier invoice: supplier (401) / bank. Recorded as a Payment "out"."""
    check_date(date)
    if mode not in MODES:
        raise LedgerError(f"unknown payment mode {mode!r}")
    purchase = s.get(PurchaseInvoice, purchase_id)
    if purchase is None:
        raise LedgerError("unknown supplier invoice")
    if purchase.paid:
        raise LedgerError(f"{purchase.number} is already paid")
    entry = post(
        s,
        date,
        f"Règlement {purchase.number}",
        [
            LineIn(
                "401",
                debit=purchase.total_ttc,
                currency=_fx_tag(s, purchase.currency),
                fx=round(purchase.total_ttc / purchase.rate) if _fx_tag(s, purchase.currency) else 0,
            ),
            LineIn(bank_code, credit=purchase.total_ttc),
        ],
        reference=purchase.number,
        journal="BQ",
    )
    purchase.paid = True
    purchase.payment_entry_id = entry.id
    s.add(purchase)
    s.add(
        Payment(
            date=date,
            amount=purchase.total_ttc,
            direction="out",
            mode=mode,
            contact_id=purchase.contact_id,
            purchase_id=purchase.id,
            label=f"Règlement {purchase.number}",
            entry_id=entry.id,
        )
    )
    s.commit()
    return purchase
