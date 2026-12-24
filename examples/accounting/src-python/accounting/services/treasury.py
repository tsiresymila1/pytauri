"""Cash planning: the bank balance, what is still to collect and to pay, month by month."""

from datetime import date as _date

from sqlmodel import Session, func, select

from accounting.models import Account, Contact, Invoice, Line, PurchaseInvoice
from accounting.services.invoices import remaining_ttc


def bank_balance(s: Session) -> int:
    """Balance of the bank account (512): debits minus credits, in cents."""
    debit, credit = s.exec(
        select(func.coalesce(func.sum(Line.debit), 0), func.coalesce(func.sum(Line.credit), 0))
        .join(Account, Account.id == Line.account_id)
        .where(Account.code == "512")
    ).one()
    return int(debit) - int(credit)


def open_items(s: Session, today: str) -> dict[str, list[dict]]:
    """Unpaid customer invoices (to collect) and supplier invoices (to pay), oldest due first."""
    names = {c.id: c.name for c in s.exec(select(Contact))}
    receivable = [
        {
            "id": inv.id,
            "number": inv.number,
            "third": names.get(inv.contact_id, "?"),
            "due": inv.due,
            "amount": remaining_ttc(s, inv),
            "late": inv.due < today,
        }
        for inv in s.exec(
            select(Invoice).where(
                Invoice.kind == "invoice", Invoice.paid.is_(False), Invoice.credited.is_(False)
            )
        )
    ]
    payable = [
        {
            "id": p.id,
            "number": p.number,
            "third": names.get(p.contact_id, "?"),
            "due": p.due,
            "amount": p.total_ttc,
            "late": p.due < today,
        }
        for p in s.exec(select(PurchaseInvoice).where(PurchaseInvoice.paid.is_(False)))
    ]
    key = lambda r: r["due"]  # noqa: E731
    return {"receivable": sorted(receivable, key=key), "payable": sorted(payable, key=key)}


def forecast(s: Session, today: str, months: int = 3) -> dict:
    """Bank balance now, then each month: money in / out expected and the balance at month end.

    Late items (due before today) are counted in the current month.
    """
    items = open_items(s, today)
    balance = bank_balance(s)
    y, m = int(today[:4]), int(today[5:7])
    keys = []
    for i in range(months):
        mm = m + i
        keys.append(f"{y + (mm - 1) // 12:04d}-{(mm - 1) % 12 + 1:02d}")
    def month_of(due: str) -> str:
        return keys[0] if due < today else (due[:7] if due[:7] in keys else "")
    flows = {k: {"in": 0, "out": 0} for k in keys}
    for r in items["receivable"]:
        k = month_of(r["due"])
        if k:
            flows[k]["in"] += r["amount"]
    for p in items["payable"]:
        k = month_of(p["due"])
        if k:
            flows[k]["out"] += p["amount"]
    out, running = [], balance
    for k in keys:
        running += flows[k]["in"] - flows[k]["out"]
        out.append({"month": k, **flows[k], "end": running})
    return {
        "balance": balance,
        "months": out,
        "later_in": sum(r["amount"] for r in items["receivable"] if r["due"][:7] > keys[-1]),
        "later_out": sum(p["amount"] for p in items["payable"] if p["due"][:7] > keys[-1]),
        "today": _date.fromisoformat(today).isoformat(),
    }
