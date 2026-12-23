"""Bank statements: import and reconciliation."""

from typing import Any

from pydantic import BaseModel

from accounting import db
from accounting.api.common import command, fail
from accounting.errors import LedgerError
from accounting.services import bank


class StatementIn(BaseModel):
    text: str


@command(perm="write")
def bank_import(body: StatementIn) -> dict[str, Any]:
    try:
        rows = bank.parse_statement(body.text)
        with db.write_lock, db.session() as s:
            return {"added": bank.import_statement(s, rows), "read": len(rows)}
    except LedgerError as e:
        raise fail(e) from e


@command(perm="write")
def bank_reconcile() -> dict[str, Any]:
    with db.write_lock, db.session() as s:
        return bank.reconcile(s)
