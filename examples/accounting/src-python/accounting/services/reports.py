"""Reports: sums per account, trial balance, P&L, balance sheet, general ledger, dashboard."""

from dataclasses import dataclass
from datetime import date as _date

from sqlalchemy import and_
from sqlalchemy.sql.elements import ColumnElement
from sqlmodel import Session, col, func, select

from accounting.errors import LedgerError
from accounting.models import Account, Entry, Invoice, Line
from accounting.services.invoices import remaining_ttc
from accounting.services.journal import is_closed


@dataclass
class Totals:
    debit: int
    credit: int


def year_filter(year: str | None) -> ColumnElement[bool] | None:
    if year is None:
        return None
    return (Entry.date >= f"{year}-01-01") & (Entry.date < f"{int(year) + 1}-01-01")


def totals_by_account(
    s: Session, year: str | None = None, *, closing: bool = True
) -> dict[str, tuple[Account, Totals]]:
    """Sum of debits and credits per account (one SQL aggregate).

    `closing=False` leaves out the year-end closing entries (the P&L of the year).
    """
    q = (
        select(
            Account,
            func.coalesce(func.sum(Line.debit), 0),
            func.coalesce(func.sum(Line.credit), 0),
        )
        .join(Line, Line.account_id == Account.id, isouter=True)
        .join(Entry, Entry.id == Line.entry_id, isouter=True)
        .group_by(Account.id)
        .order_by(Account.code)
    )
    conds = [
        c
        for c in (year_filter(year), None if closing else (Entry.kind == "normal"))
        if c is not None
    ]
    if conds:
        q = q.where(and_(*conds) | Entry.id.is_(None))
    return {a.code: (a, Totals(int(d), int(c))) for a, d, c in s.exec(q)}


def balance(account: Account, t: Totals) -> int:
    """Positive on the account's normal side (debit for assets and expenses)."""
    natural_debit = account.kind in ("asset", "expense")
    return t.debit - t.credit if natural_debit else t.credit - t.debit


def trial_balance(s: Session, year: str | None = None) -> list[dict]:
    rows = []
    for code, (account, t) in totals_by_account(s, year).items():
        if t.debit or t.credit:
            rows.append(
                {
                    "code": code,
                    "name": account.name,
                    "kind": account.kind,
                    "debit": t.debit,
                    "credit": t.credit,
                }
            )
    return rows


def income_statement(s: Session, year: str | None = None) -> dict:
    data = totals_by_account(s, year, closing=False)
    revenue = [
        (c, a.name, balance(a, t))
        for c, (a, t) in data.items()
        if a.kind == "revenue" and t.debit + t.credit
    ]
    expense = [
        (c, a.name, balance(a, t))
        for c, (a, t) in data.items()
        if a.kind == "expense" and t.debit + t.credit
    ]
    total_revenue = sum(v for _, _, v in revenue)
    total_expense = sum(v for _, _, v in expense)
    return {
        "revenue": [{"code": c, "name": n, "amount": v} for c, n, v in revenue],
        "expense": [{"code": c, "name": n, "amount": v} for c, n, v in expense],
        "total_revenue": total_revenue,
        "total_expense": total_expense,
        "result": total_revenue - total_expense,
    }


def balance_sheet(s: Session, year: str | None = None) -> dict:
    data = totals_by_account(s, year)
    # the year's result is in accounts 120/129 once closed, and in the P&L until then
    closed_result = sum(
        balance(a, t) for c, (a, t) in data.items() if c in ("120", "129")
    )
    result = income_statement(s, year)["result"] - closed_result

    def side(kinds: tuple[str, ...]) -> list[dict]:
        return [
            {"code": c, "name": a.name, "amount": balance(a, t)}
            for c, (a, t) in data.items()
            if a.kind in kinds and (t.debit or t.credit)
        ]

    assets = side(("asset",))
    equity = side(("equity",))
    liabilities = side(("liability",))
    total_assets = sum(r["amount"] for r in assets)
    total_passif = (
        sum(r["amount"] for r in equity)
        + sum(r["amount"] for r in liabilities)
        + result
    )
    return {
        "assets": assets,
        "liabilities": liabilities,
        "equity": equity,
        "result": result,
        "total_assets": total_assets,
        "total_liabilities_equity": total_passif,
    }


def ledger(s: Session, code: str, year: str | None = None) -> dict:
    account = s.exec(select(Account).where(Account.code == code)).first()
    if account is None:
        raise LedgerError(f"unknown account {code}")
    q = (
        select(Entry.date, Entry.label, Entry.reference, Line.debit, Line.credit)
        .join(Line, Line.entry_id == Entry.id)
        .where(Line.account_id == account.id)
        .order_by(Entry.date, Entry.id)
    )
    if (cond := year_filter(year)) is not None:
        q = q.where(cond)
    running = 0
    rows = []
    for d, label, ref, debit, credit in s.exec(q):
        running += (
            (debit - credit)
            if account.kind in ("asset", "expense")
            else (credit - debit)
        )
        rows.append(
            {
                "date": d,
                "label": label,
                "reference": ref,
                "debit": debit,
                "credit": credit,
                "balance": running,
            }
        )
    return {
        "code": account.code,
        "name": account.name,
        "rows": rows,
        "balance": running,
    }


def dashboard(s: Session, year: str) -> dict:
    data = totals_by_account(s, year)
    inc = income_statement(s, year)
    receivable = balance(*data["411"])
    cash = sum(balance(*data[c]) for c in ("512", "530") if c in data)
    today = _date.today().isoformat()
    open_invoices = s.exec(select(Invoice).where(Invoice.paid == False)).all()  # noqa: E712
    # a cancelled invoice and a credit note are not money to collect
    overdue = [i for i in open_invoices if i.due < today and i.kind == "invoice" and not i.credited]
    return {
        "year": year,
        "closed": is_closed(s, year),
        "revenue": inc["total_revenue"],
        "expense": inc["total_expense"],
        "result": inc["result"],
        "receivable": receivable,
        "cash": cash,
        "open_invoices": len(open_invoices),
        "overdue_invoices": len(overdue),
        "overdue_amount": sum(remaining_ttc(s, i) for i in overdue),
    }


AGE_BUCKETS = ("0-30", "31-60", "61-90", "90+")


def aged_receivables(session: Session, as_of: str) -> list[dict]:
    """Unpaid invoices per customer, by days past due at `as_of` (the balance âgée)."""
    from accounting.models import Contact  # noqa: PLC0415

    today = _date.fromisoformat(as_of)
    names = {c.id: c.name for c in session.exec(select(Contact))}
    by_customer: dict[int, dict] = {}
    for inv in session.exec(
        select(Invoice).where(
            col(Invoice.paid).is_(False),
            col(Invoice.credited).is_(False),
            Invoice.kind == "invoice",
            Invoice.date <= as_of,
        )
    ):
        late = (today - _date.fromisoformat(inv.due)).days
        bucket = 0 if late <= 30 else 1 if late <= 60 else 2 if late <= 90 else 3
        row = by_customer.setdefault(
            inv.contact_id,
            {
                "contact": names.get(inv.contact_id, "?"),
                "buckets": [0, 0, 0, 0],
                "total": 0,
            },
        )
        owed = remaining_ttc(session, inv)
        row["buckets"][bucket] += owed
        row["total"] += owed
    return sorted(by_customer.values(), key=lambda r: -r["total"])
