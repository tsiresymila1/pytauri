"""Lettrage: lines of one third that cancel each other get the same letter.

A letter is valid when the chosen lines balance (debits equal credits) on one account.
"""

from sqlmodel import Session, col, select

from accounting.errors import LedgerError
from accounting.models import Account, Contact, Entry, Invoice, Line

ALPHABET = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"


def _customer_of(s: Session) -> dict[int, int]:
    """Entry id -> customer id, for the invoice and payment entries (their 411 lines)."""
    mapping: dict[int, int] = {}
    for inv in s.exec(select(Invoice)):
        for entry_id in (inv.entry_id, inv.payment_entry_id):
            if entry_id is not None:
                mapping[entry_id] = inv.contact_id
    return mapping


def open_lines(s: Session, code: str, contact_id: int | None = None) -> list[dict]:
    """Unlettered lines of an account (411 customers, 401 suppliers), optionally of one third."""
    account = s.exec(select(Account).where(Account.code == code)).first()
    if account is None:
        raise LedgerError(f"unknown account {code}")
    customers = _customer_of(s)
    names = {c.id: c.name for c in s.exec(select(Contact))}
    rows = []
    for line, entry in s.exec(
        select(Line, Entry)
        .join(Entry, Entry.id == Line.entry_id)
        .where(Line.account_id == account.id, col(Line.letter).is_(None))
        .order_by(Entry.date, Line.id)
    ):
        third = customers.get(entry.id)
        if contact_id is not None and third != contact_id:
            continue
        rows.append(
            {
                "id": line.id,
                "date": entry.date,
                "label": entry.label,
                "reference": entry.reference,
                "third": names.get(third, "") if third else "",
                "amount": line.debit - line.credit,
            }
        )
    return rows


def next_letter(s: Session) -> str:
    used = set(s.exec(select(Line.letter).where(col(Line.letter).is_not(None))).all())
    for size in range(1, 4):
        from itertools import product  # noqa: PLC0415

        for combo in product(ALPHABET, repeat=size):
            candidate = "".join(combo)
            if candidate not in used:
                return candidate
    raise LedgerError("no free letter left")


def letter(s: Session, line_ids: list[int]) -> str:
    if len(line_ids) < 2:
        raise LedgerError("choose at least two lines to letter")
    lines = list(s.exec(select(Line).where(col(Line.id).in_(line_ids))))
    if len(lines) != len(set(line_ids)):
        raise LedgerError("unknown line")
    if any(line.letter for line in lines):
        raise LedgerError("a line is already lettered")
    if len({line.account_id for line in lines}) != 1:
        raise LedgerError("lines of one account only")
    if sum(line.debit - line.credit for line in lines) != 0:
        raise LedgerError(
            "the chosen lines do not balance: lettering needs a zero total"
        )
    code = next_letter(s)
    for line in lines:
        line.letter = code
        s.add(line)
    s.commit()
    return code


def unletter(s: Session, code: str) -> int:
    lines = list(s.exec(select(Line).where(Line.letter == code)))
    if not lines:
        raise LedgerError(f"no line with letter {code}")
    for line in lines:
        line.letter = None
        s.add(line)
    s.commit()
    return len(lines)


def lettered(s: Session, code: str) -> list[dict]:
    """The lettered groups of an account: letter -> lines (for the list and the unletter action)."""
    account = s.exec(select(Account).where(Account.code == code)).first()
    if account is None:
        raise LedgerError(f"unknown account {code}")
    groups: dict[str, list[dict]] = {}
    for line, entry in s.exec(
        select(Line, Entry)
        .join(Entry, Entry.id == Line.entry_id)
        .where(Line.account_id == account.id, col(Line.letter).is_not(None))
        .order_by(Line.letter, Entry.date)
    ):
        groups.setdefault(line.letter or "", []).append(
            {
                "date": entry.date,
                "label": entry.label,
                "amount": line.debit - line.credit,
            }
        )
    return [{"letter": k, "lines": v} for k, v in groups.items()]
