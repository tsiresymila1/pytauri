"""VAT: the VAT summary of a year and the CA3-style return summary of a period."""

from sqlmodel import Session, select

from accounting.errors import check_date
from accounting.models import Account, Entry, Invoice, InvoiceLine, Line
from accounting.services.reports import balance, totals_by_account


def vat(s: Session, year: str | None = None) -> dict:
    """VAT summary of the year: collected minus deductible = VAT to pay (or to recover)."""
    data = totals_by_account(s, year, closing=False)
    collected = balance(*data["44571"]) if "44571" in data else 0
    deductible = balance(*data["44566"]) if "44566" in data else 0
    return {
        "collected": collected,
        "deductible": deductible,
        "due": collected - deductible,
    }


def ca3(s: Session, start: str, end: str) -> dict:
    """VAT per rate from the invoices of the period, and the deductible VAT from the journal.

    A summary to fill the CA3 return, not the official form.
    """
    check_date(start)
    check_date(end)
    rows = s.exec(
        select(InvoiceLine.vat_rate, InvoiceLine.quantity, InvoiceLine.unit_price)
        .join(Invoice, Invoice.id == InvoiceLine.invoice_id)
        .where(Invoice.date >= start, Invoice.date <= end)
    ).all()
    by_rate: dict[int, int] = {}
    for rate, qty, price in rows:
        by_rate[rate] = by_rate.get(rate, 0) + qty * price
    sales = [
        {"rate": r, "base": base, "vat": round(base * r / 100)}
        for r, base in sorted(by_rate.items(), reverse=True)
    ]
    collected = sum(x["vat"] for x in sales)
    # the journal's view of the same period: must agree with the invoices
    q = (
        select(Account.code, Line.debit, Line.credit)
        .join(Line, Line.account_id == Account.id)
        .join(Entry, Entry.id == Line.entry_id)
        .where(
            Account.code.in_(["44571", "44566"]),
            Entry.kind == "normal",
            Entry.date >= start,
            Entry.date <= end,
        )
    )
    book_collected = book_deductible = 0
    for code, debit, credit in s.exec(q):
        if code == "44571":
            book_collected += credit - debit
        else:
            book_deductible += debit - credit
    return {
        "start": start,
        "end": end,
        "sales": sales,
        "base_total": sum(x["base"] for x in sales),
        "collected": collected,
        "deductible": book_deductible,
        "due": collected - book_deductible,
        "journal_collected": book_collected,
        "consistent": book_collected == collected,
    }
