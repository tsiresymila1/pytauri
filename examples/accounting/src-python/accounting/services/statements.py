"""Account statements (relevés): a third's invoices and settlements with a running balance."""

from sqlmodel import Session, select

from accounting.errors import LedgerError
from accounting.models import Contact, Invoice, Payment, PurchaseInvoice


def statement(s: Session, contact_id: int, year: str) -> dict:
    """Rows dated in `year`, debit / credit, running balance (debit minus credit).

    Customer: an invoice is a debit, a credit note a credit, a payment in a credit, a refund a debit.
    Supplier: a supplier invoice is a credit, a payment out a debit.
    """
    contact = s.get(Contact, contact_id)
    if contact is None:
        raise LedgerError("unknown third")
    start, end = f"{year}-01-01", f"{int(year) + 1}-01-01"
    rows: list[dict] = []
    if contact.is_customer:
        for inv in s.exec(
            select(Invoice).where(
                Invoice.contact_id == contact_id, Invoice.date >= start, Invoice.date < end
            )
        ):
            is_credit = inv.kind == "credit"
            rows.append(
                {
                    "date": inv.date,
                    "label": f"{inv.number}" + (" (avoir)" if is_credit else ""),
                    "debit": 0 if is_credit else inv.total_ttc,
                    "credit": inv.total_ttc if is_credit else 0,
                    "_order": inv.id,
                }
            )
        for pay in s.exec(
            select(Payment).where(
                Payment.contact_id == contact_id,
                Payment.purchase_id.is_(None),  # customer side only
                Payment.date >= start,
                Payment.date < end,
            )
        ):
            rows.append(
                {
                    "date": pay.date,
                    "label": pay.label,
                    "debit": pay.amount if pay.direction == "out" else 0,
                    "credit": pay.amount if pay.direction == "in" else 0,
                    "_order": 10**9 + pay.id,
                }
            )
    if contact.is_supplier:
        for pur in s.exec(
            select(PurchaseInvoice).where(
                PurchaseInvoice.contact_id == contact_id,
                PurchaseInvoice.date >= start,
                PurchaseInvoice.date < end,
            )
        ):
            rows.append(
                {
                    "date": pur.date,
                    "label": pur.number,
                    "debit": 0,
                    "credit": pur.total_ttc,
                    "_order": pur.id,
                }
            )
        for pay in s.exec(
            select(Payment).where(
                Payment.contact_id == contact_id,
                Payment.purchase_id.is_not(None),
                Payment.date >= start,
                Payment.date < end,
            )
        ):
            rows.append(
                {
                    "date": pay.date,
                    "label": pay.label,
                    "debit": pay.amount,
                    "credit": 0,
                    "_order": 10**9 + pay.id,
                }
            )
    rows.sort(key=lambda r: (r["date"], r["_order"]))
    balance = 0
    for r in rows:
        balance += r["debit"] - r["credit"]
        r["balance"] = balance
        del r["_order"]
    return {"contact": contact.name, "rows": rows, "balance": balance}
