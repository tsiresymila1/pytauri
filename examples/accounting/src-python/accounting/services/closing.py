"""Year end: the result goes to accounts 120 or 129, then the year is locked."""

from sqlmodel import Session

from accounting.errors import LedgerError, check_date
from accounting.models import FiscalYear
from accounting.services.journal import LineIn, is_closed, post
from accounting.services.reports import balance, totals_by_account


def close_year(s: Session, year: str) -> int | None:
    """Transfer the year's result to 120 (profit) or 129 (loss), then lock the year.

    Returns the closing entry id, or None when the year had no P&L movement.
    """
    if is_closed(s, year):
        raise LedgerError(f"fiscal year {year} is already closed")
    check_date(f"{year}-12-31")
    data = totals_by_account(s, year, closing=False)
    lines: list[LineIn] = []
    result = 0
    for code, (account, t) in data.items():
        if account.kind not in ("revenue", "expense") or not (t.debit or t.credit):
            continue
        amount = balance(account, t)
        result += amount if account.kind == "revenue" else -amount
        if account.kind == "revenue":
            lines.append(LineIn(code, debit=amount))  # close revenue: debit
        else:
            lines.append(LineIn(code, credit=amount))  # close expense: credit
    entry_id = None
    if lines:
        if result >= 0:
            lines.append(LineIn("120", credit=result))
        else:
            lines.append(LineIn("129", debit=-result))
        entry_id = post(s, f"{year}-12-31", f"Clôture {year}", lines, kind="closing").id
    s.add(FiscalYear(year=year, closed=True))
    s.commit()
    return entry_id
