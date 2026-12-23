"""Accounting: double-entry bookkeeping in a native-looking window (pytauri-next).

Commands are plain functions: the UI calls `pyInvoke("name", body)`, Python returns
JSON-able models. Business rules live in `ledger`, storage in `db` and `models`.
"""

import csv
from pathlib import Path
from typing import Any, Optional

from pydantic import BaseModel
from pytauri_wheel import AppHandle, Commands, InvokeException, Manager, run
from sqlmodel import select

from accounting import db, ledger
from accounting.ledger import InvoiceLineIn, LedgerError, LineIn
from accounting.models import Account, Contact, Entry, Invoice, InvoiceLine, Line

commands = Commands()


def _amt(cents: int) -> str:
    """Cents as the French CSV convention: "1234,50" (Excel with ';' separators)."""
    return f"{cents / 100:.2f}".replace(".", ",")


def _fail(e: Exception) -> InvokeException:
    return InvokeException(str(e))


class Year(BaseModel):
    year: str


class YearOpt(BaseModel):
    year: Optional[str] = None


class ContactIn(BaseModel):
    id: Optional[int] = None
    name: str
    is_customer: bool = True
    is_supplier: bool = False
    email: str = ""
    tax_id: str = ""


class LineModel(BaseModel):
    code: str
    debit: int = 0
    credit: int = 0


class EntryIn(BaseModel):
    date: str
    label: str
    reference: str = ""
    lines: list[LineModel]


class InvoiceLineModel(BaseModel):
    description: str
    quantity: int = 1
    unit_price: int
    vat_rate: int = 20


class InvoiceIn(BaseModel):
    contact_id: int
    date: str
    due: str
    lines: list[InvoiceLineModel]


class PayIn(BaseModel):
    id: int
    date: str


class LedgerQuery(BaseModel):
    code: str
    year: Optional[str] = None


class ExportIn(BaseModel):
    report: str  # "trial-balance" | "entries"
    year: Optional[str] = None


# --- reference data ------------------------------------------------------------


@commands.command()
def accounts() -> list[dict[str, Any]]:
    with db.session() as s:
        return [a.model_dump() for a in s.exec(select(Account).order_by(Account.code))]


@commands.command()
def contacts() -> list[dict[str, Any]]:
    with db.session() as s:
        return [c.model_dump() for c in s.exec(select(Contact).order_by(Contact.name))]


@commands.command()
def contact_save(body: ContactIn) -> dict[str, Any]:
    try:
        with db.write_lock, db.session() as s:
            contact = s.get(Contact, body.id) if body.id else None
            if contact is None:
                contact = Contact()
            if not body.name.strip():
                raise LedgerError("a contact needs a name")
            for field, value in body.model_dump(exclude={"id"}).items():
                setattr(
                    contact, field, value.strip() if isinstance(value, str) else value
                )
            s.add(contact)
            s.commit()
            s.refresh(contact)
            return contact.model_dump()
    except LedgerError as e:
        raise _fail(e) from e


# --- journal -------------------------------------------------------------------


@commands.command()
def entries(body: YearOpt) -> list[dict[str, Any]]:
    """The latest 300 entries, with their lines."""
    with db.session() as s:
        q = select(Entry).order_by(Entry.date.desc(), Entry.id.desc()).limit(300)
        if body.year:
            q = q.where(
                Entry.date >= f"{body.year}-01-01",
                Entry.date < f"{int(body.year) + 1}-01-01",
            )
        out = []
        accounts_by_id = {a.id: a for a in s.exec(select(Account))}
        for e in s.exec(q):
            lines = [
                {
                    "code": accounts_by_id[ln.account_id].code,
                    "name": accounts_by_id[ln.account_id].name,
                    "debit": ln.debit,
                    "credit": ln.credit,
                }
                for ln in s.exec(
                    select(Line).where(Line.entry_id == e.id).order_by(Line.id)
                )
            ]
            out.append(
                {
                    "id": e.id,
                    "date": e.date,
                    "label": e.label,
                    "reference": e.reference,
                    "lines": lines,
                }
            )
        return out


@commands.command()
def entry_post(body: EntryIn) -> dict[str, Any]:
    try:
        with db.write_lock, db.session() as s:
            entry = ledger.post(
                s,
                body.date,
                body.label,
                [LineIn(ln.code, ln.debit, ln.credit) for ln in body.lines],
                body.reference,
            )
            return {"id": entry.id}
    except LedgerError as e:
        raise _fail(e) from e


# --- invoices ------------------------------------------------------------------


@commands.command()
def invoices(body: YearOpt) -> list[dict[str, Any]]:
    with db.session() as s:
        q = select(Invoice).order_by(Invoice.date.desc(), Invoice.id.desc()).limit(500)
        if body.year:
            q = q.where(
                Invoice.date >= f"{body.year}-01-01",
                Invoice.date < f"{int(body.year) + 1}-01-01",
            )
        names = {c.id: c.name for c in s.exec(select(Contact))}
        out = []
        for inv in s.exec(q):
            lines = list(
                s.exec(
                    select(InvoiceLine)
                    .where(InvoiceLine.invoice_id == inv.id)
                    .order_by(InvoiceLine.id)
                )
            )
            out.append(
                {
                    **inv.model_dump(),
                    "contact": names.get(inv.contact_id, "?"),
                    "lines": [ln.model_dump() for ln in lines],
                }
            )
        return out


@commands.command()
def invoice_issue(body: InvoiceIn) -> dict[str, Any]:
    try:
        with db.write_lock, db.session() as s:
            inv = ledger.issue_invoice(
                s,
                body.contact_id,
                body.date,
                body.due,
                [
                    InvoiceLineIn(
                        ln.description, ln.quantity, ln.unit_price, ln.vat_rate
                    )
                    for ln in body.lines
                ],
            )
            return {"id": inv.id, "number": inv.number}
    except LedgerError as e:
        raise _fail(e) from e


@commands.command()
def invoice_pay(body: PayIn) -> dict[str, Any]:
    try:
        with db.write_lock, db.session() as s:
            inv = ledger.pay_invoice(s, body.id, body.date)
            return {"id": inv.id, "number": inv.number}
    except LedgerError as e:
        raise _fail(e) from e


# --- reports -------------------------------------------------------------------


@commands.command()
def dashboard(body: Year) -> dict[str, Any]:
    with db.session() as s:
        return ledger.dashboard(s, body.year)


@commands.command()
def vat_summary(body: YearOpt) -> dict[str, Any]:
    with db.session() as s:
        return ledger.vat(s, body.year)


@commands.command()
def close_year(body: Year) -> dict[str, Any]:
    """Transfer the result to 120/129 and lock the year."""
    try:
        with db.write_lock, db.session() as s:
            return {"entry_id": ledger.close_year(s, body.year)}
    except LedgerError as e:
        raise _fail(e) from e


@commands.command()
def trial_balance(body: YearOpt) -> list[dict[str, Any]]:
    with db.session() as s:
        return ledger.trial_balance(s, body.year)


@commands.command()
def income_statement(body: YearOpt) -> dict[str, Any]:
    with db.session() as s:
        return ledger.income_statement(s, body.year)


@commands.command()
def balance_sheet(body: YearOpt) -> dict[str, Any]:
    with db.session() as s:
        return ledger.balance_sheet(s, body.year)


@commands.command()
def ledger_of(body: LedgerQuery) -> dict[str, Any]:
    try:
        with db.session() as s:
            return ledger.ledger(s, body.code, body.year)
    except LedgerError as e:
        raise _fail(e) from e


@commands.command()
def export_csv(body: ExportIn) -> str:
    """Write a CSV in ~/Documents/Accounting and return its path."""
    out_dir = Path.home() / "Documents" / "Accounting"
    out_dir.mkdir(parents=True, exist_ok=True)
    suffix = body.year or "all"
    path = out_dir / f"{body.report}-{suffix}.csv"
    with db.session() as s, path.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f, delimiter=";")
        if body.report == "trial-balance":
            w.writerow(["Code", "Account", "Debit", "Credit"])
            for r in ledger.trial_balance(s, body.year):
                w.writerow([r["code"], r["name"], _amt(r["debit"]), _amt(r["credit"])])
        elif body.report == "entries":
            w.writerow(["Date", "Reference", "Label", "Account", "Debit", "Credit"])
            names = {a.id: a for a in s.exec(select(Account))}
            q = (
                select(Entry, Line)
                .join(Line, Line.entry_id == Entry.id)
                .order_by(Entry.date, Entry.id, Line.id)
            )
            for e, line in s.exec(q):
                if body.year and not e.date.startswith(body.year):
                    continue
                a = names[line.account_id]
                w.writerow(
                    [
                        e.date,
                        e.reference,
                        e.label,
                        f"{a.code} {a.name}",
                        _amt(line.debit),
                        _amt(line.credit),
                    ]
                )
        else:
            raise _fail(LedgerError(f"unknown report {body.report!r}"))
    return str(path)


def _setup(app_handle: AppHandle) -> None:
    data_dir = Path(Manager.path(app_handle).app_data_dir())
    data_dir.mkdir(parents=True, exist_ok=True)
    db.init(data_dir / "accounting.sqlite")


def main() -> int:
    """Run the app."""
    return run(commands, setup=_setup)
