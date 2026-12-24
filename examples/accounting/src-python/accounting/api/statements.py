"""Account statements (relevés) of a customer or supplier."""

import csv
from pathlib import Path
from typing import Any

from pydantic import BaseModel

from accounting import db
from accounting.api.common import command, fail
from accounting.errors import LedgerError
from accounting.models import Contact
from accounting.services import statements as service


class StatementIn(BaseModel):
    contact_id: int
    year: str


@command(perm="read")
def statement(body: StatementIn) -> dict[str, Any]:
    try:
        with db.session() as s:
            return service.statement(s, body.contact_id, body.year)
    except LedgerError as e:
        raise fail(e) from e


@command(perm="read")
def statement_csv(body: StatementIn) -> str:
    """Write the statement as a CSV (;, UTF-8 with BOM, decimal comma) in ~/Documents/Accounting."""
    with db.session() as s:
        try:
            st = service.statement(s, body.contact_id, body.year)
        except LedgerError as e:
            raise fail(e) from e
        contact = s.get(Contact, body.contact_id)
    out_dir = Path.home() / "Documents" / "Accounting"
    out_dir.mkdir(parents=True, exist_ok=True)
    safe = "".join(c if c.isalnum() else "_" for c in (contact.name if contact else "tiers"))
    path = out_dir / f"releve-{safe}-{body.year}.csv"

    def amount(cents: int) -> str:
        return f"{cents / 100:.2f}".replace(".", ",")

    with path.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["Date", "Libellé", "Débit", "Crédit", "Solde"])
        for r in st["rows"]:
            w.writerow([r["date"], r["label"], amount(r["debit"]), amount(r["credit"]), amount(r["balance"])])
    return str(path)
