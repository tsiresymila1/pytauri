"""Reports, year end, VAT and CSV exports."""

import csv
from datetime import date
from pathlib import Path
from typing import Any, Optional

from pydantic import BaseModel
from sqlmodel import select

from accounting import db
from accounting.api.common import command, fail
from accounting.errors import LedgerError
from accounting.models import (
    Account,
    Company,
    Contact,
    Entry,
    Invoice,
    Line,
    PurchaseInvoice,
)
from accounting.services import closing, reports, statements_pcg, tax


class Year(BaseModel):
    year: str


class YearOpt(BaseModel):
    year: Optional[str] = None


class LedgerQuery(BaseModel):
    code: str
    year: Optional[str] = None


class PeriodIn(BaseModel):
    start: str
    end: str


class ExportIn(BaseModel):
    report: str  # "trial-balance" | "entries"
    year: Optional[str] = None


def amount_csv(cents: int) -> str:
    """Cents as the French CSV convention: "1234,50" (Excel with ';' separators)."""
    return f"{cents / 100:.2f}".replace(".", ",")


@command(perm="read")
def dashboard(body: Year) -> dict[str, Any]:
    with db.session() as s:
        return reports.dashboard(s, body.year)


@command(perm="read")
def trial_balance(body: YearOpt) -> list[dict[str, Any]]:
    with db.session() as s:
        return reports.trial_balance(s, body.year)


@command(perm="read")
def income_statement(body: YearOpt) -> dict[str, Any]:
    with db.session() as s:
        return reports.income_statement(s, body.year)


@command(perm="read")
def balance_sheet(body: YearOpt) -> dict[str, Any]:
    with db.session() as s:
        return reports.balance_sheet(s, body.year)


@command(perm="read")
def bilan_pcg(body: YearOpt) -> dict[str, Any]:
    with db.session() as s:
        return statements_pcg.bilan_pcg(s, body.year)


@command(perm="read")
def compte_resultat_pcg(body: YearOpt) -> dict[str, Any]:
    with db.session() as s:
        return statements_pcg.compte_resultat_pcg(s, body.year)


@command(perm="read")
def ledger_of(body: LedgerQuery) -> dict[str, Any]:
    try:
        with db.session() as s:
            return reports.ledger(s, body.code, body.year)
    except LedgerError as e:
        raise fail(e) from e


@command(perm="read")
def vat_summary(body: YearOpt) -> dict[str, Any]:
    with db.session() as s:
        return tax.vat(s, body.year)


@command(perm="read")
def ca3(body: PeriodIn) -> dict[str, Any]:
    try:
        with db.session() as s:
            return tax.ca3(s, body.start, body.end)
    except LedgerError as e:
        raise fail(e) from e


@command(perm="write")
def close_year(body: Year) -> dict[str, Any]:
    """Transfer the result to 120/129 and lock the year."""
    try:
        with db.write_lock, db.session() as s:
            return {"entry_id": closing.close_year(s, body.year)}
    except LedgerError as e:
        raise fail(e) from e


@command(perm="read")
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
            for r in reports.trial_balance(s, body.year):
                w.writerow(
                    [
                        r["code"],
                        r["name"],
                        amount_csv(r["debit"]),
                        amount_csv(r["credit"]),
                    ]
                )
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
                        amount_csv(line.debit),
                        amount_csv(line.credit),
                    ]
                )
        elif body.report in ("invoices", "purchases"):
            model = Invoice if body.report == "invoices" else PurchaseInvoice
            names = {c.id: c.name for c in s.exec(select(Contact))}
            w.writerow(["Number", "Date", "Due", "Contact", "Excl. tax", "VAT", "Total", "Paid"])
            for i in s.exec(select(model).order_by(model.date, model.id)):
                if body.year and not i.date.startswith(body.year):
                    continue
                amounts = [amount_csv(v) for v in (i.total_ht, i.total_vat, i.total_ttc)]
                w.writerow([i.number, i.date, i.due, names[i.contact_id], *amounts, "yes" if i.paid else "no"])
        elif body.report == "contacts":
            w.writerow(["Name", "Email", "Tax id", "Customer", "Supplier"])
            for c in s.exec(select(Contact).order_by(Contact.name)):
                w.writerow([c.name, c.email, c.tax_id, c.is_customer, c.is_supplier])
        elif body.report == "accounts":
            w.writerow(["Code", "Name", "Kind"])
            for a in s.exec(select(Account).order_by(Account.code)):
                w.writerow([a.code, a.name, a.kind])
        else:
            raise fail(LedgerError(f"unknown report {body.report!r}"))
    return str(path)


class AsOfIn(BaseModel):
    as_of: str


@command(perm="read")
def aged_receivables(body: AsOfIn) -> list[dict[str, Any]]:
    """Unpaid customer invoices by days past due at `as_of`."""
    with db.session() as session:
        return reports.aged_receivables(session, body.as_of)


@command(perm="read")
def export_fec(body: YearOpt) -> str:
    """Write the FEC of the year in ~/Documents/Accounting, named like the law says (SIREN+FEC+date)."""
    from accounting.services import fec  # noqa: PLC0415

    year = body.year or str(date.today().year)
    with db.session() as session:
        siren = (
            (session.get(Company, 1) or Company(id=1)).siret or "000000000"
        ).replace(" ", "")[:9]
        text = fec.build_fec(session, year)
    out_dir = Path.home() / "Documents" / "Accounting"
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{siren}FEC{year}1231.txt"
    path.write_bytes(text.encode("utf-8"))
    return str(path)


@command(perm="read")
def dashboard_monthly(body: Year) -> list[dict[str, Any]]:
    """Revenue and expenses of each month of the year (the P&L, year-end closing excluded)."""
    year = int(body.year)
    months = [{"month": f"{year}-{m:02d}", "revenue": 0, "expense": 0} for m in range(1, 13)]
    with db.session() as s:
        q = (
            select(Entry.date, Account.kind, Line.debit, Line.credit)
            .join(Line, Line.entry_id == Entry.id)
            .join(Account, Account.id == Line.account_id)
            .where(
                Entry.date >= f"{year}-01-01",
                Entry.date < f"{year + 1}-01-01",
                Entry.kind == "normal",
                Account.kind.in_(["revenue", "expense"]),
            )
        )
        for day, kind, debit, credit in s.exec(q):
            row = months[int(day[5:7]) - 1]
            if kind == "revenue":
                row["revenue"] += credit - debit
            else:
                row["expense"] += debit - credit
    return months
