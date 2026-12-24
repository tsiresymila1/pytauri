"""Journal entries: the double-entry rule, closed years and the posting of a balanced entry."""

from dataclasses import dataclass

from sqlmodel import Session, select

from accounting.errors import LedgerError, check_date
from accounting.models import Account, Entry, FiscalYear, Line

JOURNALS = ("VT", "AC", "BQ", "OD")


def is_closed(s: Session, year: str) -> bool:
    fy = s.get(FiscalYear, year)
    return fy is not None and fy.closed


@dataclass
class LineIn:
    code: str
    debit: int = 0
    credit: int = 0
    currency: str = ""
    fx: int = 0


def post(
    s: Session,
    date: str,
    label: str,
    lines: list[LineIn],
    reference: str = "",
    kind: str = "normal",
    journal: str = "OD",
) -> Entry:
    """Record a journal entry. Refuses unbalanced or one-sided entries, and closed years."""
    check_date(date)
    if is_closed(s, date[:4]):
        raise LedgerError(
            f"fiscal year {date[:4]} is closed: no entry can be added to it"
        )
    if not label.strip():
        raise LedgerError("an entry needs a label")
    if len(lines) < 2:
        raise LedgerError("an entry needs at least two lines")
    for line in lines:
        if (line.debit > 0) == (line.credit > 0):
            raise LedgerError(
                f"line {line.code}: enter a debit or a credit, not both or none"
            )
        if line.debit < 0 or line.credit < 0:
            raise LedgerError(f"line {line.code}: amounts are positive")
    total_debit = sum(line.debit for line in lines)
    total_credit = sum(line.credit for line in lines)
    if total_debit != total_credit:
        raise LedgerError(
            f"unbalanced entry: debit {total_debit} != credit {total_credit} (cents)"
        )
    accounts = {
        a.code: a
        for a in s.exec(
            select(Account).where(Account.code.in_({ln.code for ln in lines}))
        )
    }
    missing = {ln.code for ln in lines} - accounts.keys()
    if missing:
        raise LedgerError(f"unknown account(s): {', '.join(sorted(missing))}")

    if any(line.currency for line in lines):
        from accounting.services import settings as settings_service  # noqa: PLC0415

        if settings_service.get_settings(s)["multi_currency"] != "true":
            raise LedgerError("multi-currency is off: enable it in the parameters")
        for line in lines:
            if line.currency and line.currency not in settings_service.CURRENCIES:
                raise LedgerError(f"unknown currency {line.currency}")
            if line.currency and line.fx < 0:
                raise LedgerError(f"line {line.code}: the foreign amount is positive")

    if journal not in JOURNALS:
        raise LedgerError(f"journal must be one of {', '.join(JOURNALS)}")
    entry = Entry(
        date=date,
        label=label.strip(),
        reference=reference.strip(),
        kind=kind,
        journal=journal,
    )
    s.add(entry)
    s.flush()
    s.add_all(
        Line(
            entry_id=entry.id,
            account_id=accounts[line.code].id,
            debit=line.debit,
            credit=line.credit,
            currency=line.currency,
            fx_amount=line.fx,
        )
        for line in lines
    )
    s.commit()
    return entry
