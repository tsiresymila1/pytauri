"""Journal entries: list and posting."""

from typing import Any, Optional

from pydantic import BaseModel
from sqlmodel import select

from accounting import db
from accounting.api.common import command, fail
from accounting.errors import LedgerError
from accounting.models import Account, Entry, Line
from accounting.services.journal import LineIn, post


class YearOpt(BaseModel):
    year: Optional[str] = None


class LineModel(BaseModel):
    code: str
    debit: int = 0
    credit: int = 0


class EntryIn(BaseModel):
    date: str
    label: str
    reference: str = ""
    journal: str = "OD"
    lines: list[LineModel]


@command(perm="read")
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
                    "journal": e.journal,
                    "lines": lines,
                }
            )
        return out


@command(perm="write")
def entry_post(body: EntryIn) -> dict[str, Any]:
    try:
        with db.write_lock, db.session() as s:
            entry = post(
                s,
                body.date,
                body.label,
                [LineIn(ln.code, ln.debit, ln.credit) for ln in body.lines],
                body.reference,
                journal=body.journal,
            )
            return {"id": entry.id}
    except LedgerError as e:
        raise fail(e) from e
