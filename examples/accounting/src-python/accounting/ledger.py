"""Double-entry rules and reports. Every business action ends in a balanced journal entry."""

import re
from dataclasses import dataclass
from datetime import date as _date

from sqlalchemy import and_
from sqlmodel import Session, func, select

from accounting.models import (
    Account,
    Contact,
    Entry,
    FiscalYear,
    Invoice,
    InvoiceLine,
    Line,
)


class LedgerError(Exception):
    """A rule the user must fix (shown as is in the UI)."""


DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _check_date(value: str) -> str:
    if not DATE.match(value):
        raise LedgerError(f"date must be YYYY-MM-DD, got {value!r}")
    try:
        _date.fromisoformat(value)
    except ValueError:
        raise LedgerError(f"{value!r} is not a real day") from None
    return value


@dataclass
class LineIn:
    code: str
    debit: int = 0
    credit: int = 0


def _is_closed(s: Session, year: str) -> bool:
    fy = s.get(FiscalYear, year)
    return fy is not None and fy.closed


def post(
    s: Session,
    date: str,
    label: str,
    lines: list[LineIn],
    reference: str = "",
    kind: str = "normal",
) -> Entry:
    """Record a journal entry. Refuses unbalanced or one-sided entries, and closed years."""
    _check_date(date)
    if _is_closed(s, date[:4]):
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

    entry = Entry(
        date=date, label=label.strip(), reference=reference.strip(), kind=kind
    )
    s.add(entry)
    s.flush()
    s.add_all(
        Line(
            entry_id=entry.id,
            account_id=accounts[line.code].id,
            debit=line.debit,
            credit=line.credit,
        )
        for line in lines
    )
    s.commit()
    return entry


def _next_number(s: Session, year: str) -> str:
    count = s.exec(
        select(func.count())
        .select_from(Invoice)
        .where(Invoice.number.startswith(f"F{year}-"))
    ).one()
    return f"F{year}-{count + 1:04d}"


@dataclass
class InvoiceLineIn:
    description: str
    quantity: int
    unit_price: int  # cents, VAT excluded
    vat_rate: int = 20


def _totals(lines: list[InvoiceLineIn]) -> tuple[int, int]:
    ht = vat = 0
    for line in lines:
        if line.quantity <= 0 or line.unit_price < 0 or not 0 <= line.vat_rate <= 100:
            raise LedgerError(f"invalid line: {line.description!r}")
        amount = line.quantity * line.unit_price
        ht += amount
        vat += round(amount * line.vat_rate / 100)
    return ht, vat


def issue_invoice(
    s: Session, contact_id: int, date: str, due: str, lines: list[InvoiceLineIn]
) -> Invoice:
    """Issue an invoice: stores it and books customer receivable / revenue / VAT."""
    _check_date(date)
    _check_date(due)
    if due < date:
        raise LedgerError("the due date is before the invoice date")
    if not lines:
        raise LedgerError("an invoice needs at least one line")
    contact = s.get(Contact, contact_id)
    if contact is None or not contact.is_customer:
        raise LedgerError("choose a customer")
    ht, vat = _totals(lines)
    ttc = ht + vat
    number = _next_number(s, date[:4])
    entry = post(
        s,
        date,
        f"Facture {number} - {contact.name}",
        [
            LineIn("411", debit=ttc),
            LineIn("706", credit=ht),
            *([LineIn("44571", credit=vat)] if vat else []),
        ],
        reference=number,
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
    s: Session, invoice_id: int, date: str, bank_code: str = "512"
) -> Invoice:
    """Record the payment of an invoice: bank / customer receivable."""
    _check_date(date)
    invoice = s.get(Invoice, invoice_id)
    if invoice is None:
        raise LedgerError("unknown invoice")
    if invoice.paid:
        raise LedgerError(f"{invoice.number} is already paid")
    entry = post(
        s,
        date,
        f"Encaissement {invoice.number}",
        [
            LineIn(bank_code, debit=invoice.total_ttc),
            LineIn("411", credit=invoice.total_ttc),
        ],
        reference=invoice.number,
    )
    invoice.paid = True
    invoice.payment_entry_id = entry.id
    s.add(invoice)
    s.commit()
    return invoice


# --- reports -------------------------------------------------------------------


@dataclass
class Totals:
    debit: int
    credit: int


def _year_filter(year: str | None):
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
        for c in (_year_filter(year), None if closing else (Entry.kind == "normal"))
        if c is not None
    ]
    if conds:
        q = q.where(and_(*conds) | Entry.id.is_(None))
    return {a.code: (a, Totals(int(d), int(c))) for a, d, c in s.exec(q)}


def _balance(account: Account, t: Totals) -> int:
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
        (c, a.name, _balance(a, t))
        for c, (a, t) in data.items()
        if a.kind == "revenue" and t.debit + t.credit
    ]
    expense = [
        (c, a.name, _balance(a, t))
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
        _balance(a, t) for c, (a, t) in data.items() if c in ("120", "129")
    )
    result = income_statement(s, year)["result"] - closed_result

    def side(kinds: tuple[str, ...]) -> list[dict]:
        return [
            {"code": c, "name": a.name, "amount": _balance(a, t)}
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
    if (cond := _year_filter(year)) is not None:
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
    receivable = _balance(*data["411"])
    cash = sum(_balance(*data[c]) for c in ("512", "530") if c in data)
    today = _date.today().isoformat()
    open_invoices = s.exec(select(Invoice).where(Invoice.paid == False)).all()  # noqa: E712
    overdue = [i for i in open_invoices if i.due < today]
    return {
        "year": year,
        "closed": _is_closed(s, year),
        "revenue": inc["total_revenue"],
        "expense": inc["total_expense"],
        "result": inc["result"],
        "receivable": receivable,
        "cash": cash,
        "open_invoices": len(open_invoices),
        "overdue_invoices": len(overdue),
        "overdue_amount": sum(i.total_ttc for i in overdue),
    }


# --- year end -------------------------------------------------------------------


def close_year(s: Session, year: str) -> int | None:
    """Transfer the year's result to 120 (profit) or 129 (loss), then lock the year.

    Returns the closing entry id, or None when the year had no P&L movement.
    """
    if _is_closed(s, year):
        raise LedgerError(f"fiscal year {year} is already closed")
    _check_date(f"{year}-12-31")
    data = totals_by_account(s, year, closing=False)
    lines: list[LineIn] = []
    result = 0
    for code, (account, t) in data.items():
        if account.kind not in ("revenue", "expense") or not (t.debit or t.credit):
            continue
        amount = _balance(account, t)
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


def vat(s: Session, year: str | None = None) -> dict:
    """VAT summary of the year: collected minus deductible = VAT to pay (or to recover)."""
    data = totals_by_account(s, year, closing=False)
    collected = _balance(*data["44571"]) if "44571" in data else 0
    deductible = _balance(*data["44566"]) if "44566" in data else 0
    return {
        "collected": collected,
        "deductible": deductible,
        "due": collected - deductible,
    }
