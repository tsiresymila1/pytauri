"""Bank statements: CSV parsing, import without duplicates, matching with account 512."""

from datetime import date as _date

from sqlmodel import Session, select

from accounting.errors import DATE, LedgerError, check_date
from accounting.models import Account, BankLine, Entry, Line


def parse_statement(text: str) -> list[tuple[str, str, int]]:
    """A bank statement as CSV: `date;label;amount` (or `,`), one line per movement.

    Dates: YYYY-MM-DD or DD/MM/YYYY. Amounts: "-12,50", "1 234.5", "+3". A header line is skipped.
    """
    rows: list[tuple[str, str, int]] = []
    for number, raw in enumerate(text.splitlines(), start=1):
        line = raw.strip()
        if not line:
            continue
        sep = ";" if ";" in line else ","
        parts = [p.strip() for p in line.split(sep)]
        if len(parts) < 3:
            raise LedgerError(f"line {number}: expected date;label;amount")
        date_text, label, amount_text = parts[0], parts[1], parts[2]
        if "/" in date_text:
            try:
                day, month, year = date_text.split("/")
                date_text = f"{int(year):04d}-{int(month):02d}-{int(day):02d}"
            except ValueError:
                raise LedgerError(
                    f"line {number}: date {date_text!r} is not DD/MM/YYYY"
                ) from None
        if not DATE.match(date_text):
            if number == 1:
                continue  # header
            raise LedgerError(f"line {number}: date {date_text!r} is not a date")
        cleaned = amount_text.replace(" ", "").replace("\u202f", "").replace(",", ".")
        try:
            amount = round(float(cleaned) * 100)
        except ValueError:
            raise LedgerError(
                f"line {number}: amount {amount_text!r} is not a number"
            ) from None
        rows.append((date_text, label, amount))
    return rows


def import_statement(s: Session, rows: list[tuple[str, str, int]]) -> int:
    """Add statement lines (date, label, signed cents); exact duplicates are skipped."""
    existing = {(b.date, b.label, b.amount) for b in s.exec(select(BankLine))}
    added = 0
    for date, label, amount in rows:
        check_date(date)
        if (date, label, amount) in existing:
            continue
        s.add(BankLine(date=date, label=label, amount=amount))
        existing.add((date, label, amount))
        added += 1
    s.commit()
    return added


def reconcile(s: Session, window_days: int = 5) -> dict:
    """Match each unmatched statement line to a bank-account journal line of the same amount.

    Candidates: same amount, date within `window_days`, not matched yet; the closest date wins.
    """
    bank = s.exec(select(Account).where(Account.code == "512")).first()
    if bank is None:
        raise LedgerError("no bank account 512 in the chart")
    used = set(
        s.exec(
            select(BankLine.matched_line_id).where(
                BankLine.matched_line_id.is_not(None)
            )
        ).all()
    )
    book = [
        (line, entry)
        for line, entry in s.exec(
            select(Line, Entry)
            .join(Entry, Entry.id == Line.entry_id)
            .where(Line.account_id == bank.id, Entry.kind == "normal")
        )
    ]
    matched = unmatched_bank = 0
    for b in s.exec(
        select(BankLine)
        .where(BankLine.matched_line_id.is_(None))
        .order_by(BankLine.date)
    ).all():
        best = None
        for line, entry in book:
            if line.id in used or (line.debit - line.credit) != b.amount:
                continue
            gap = abs(
                (_date.fromisoformat(entry.date) - _date.fromisoformat(b.date)).days
            )
            if gap <= window_days and (best is None or gap < best[0]):
                best = (gap, line.id)
        if best is None:
            unmatched_bank += 1
            continue
        b.matched_line_id = best[1]
        used.add(best[1])
        s.add(b)
        matched += 1
    s.commit()
    unmatched_book = [
        {"date": entry.date, "label": entry.label, "amount": line.debit - line.credit}
        for line, entry in book
        if line.id not in used
    ]
    unmatched_bank_rows = [
        {"id": b.id, "date": b.date, "label": b.label, "amount": b.amount}
        for b in s.exec(
            select(BankLine)
            .where(BankLine.matched_line_id.is_(None))
            .order_by(BankLine.date)
        )
    ]
    return {
        "matched": matched,
        "unmatched_bank": unmatched_bank_rows,
        "unmatched_book": unmatched_book,
        "statement_total": sum(b.amount for b in s.exec(select(BankLine))),
    }
