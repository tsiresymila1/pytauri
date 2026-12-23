"""Payment reminders (relances): overdue invoices per customer, the reminder letter."""

import base64
from pathlib import Path
from typing import Any

from pydantic import BaseModel

from accounting import db
from accounting.api.common import command, fail
from accounting.errors import LedgerError
from accounting.services import reminders as service


class AsOfIn(BaseModel):
    as_of: str


class ReminderIn(BaseModel):
    contact_id: int
    as_of: str


@command(perm="read")
def reminders(body: AsOfIn) -> list[dict[str, Any]]:
    with db.session() as session:
        return service.overdue(session, body.as_of)


@command(perm="read")
def reminder_preview(body: ReminderIn) -> str:
    """The reminder letter as base64 PDF, for the preview."""
    with db.session() as session:
        try:
            return base64.b64encode(
                service.reminder_pdf(session, body.contact_id, body.as_of)
            ).decode("ascii")
        except (LedgerError, ValueError) as e:
            raise fail(e) from e


@command(perm="read")
def reminder_save(body: ReminderIn) -> str:
    """Write the reminder letter in ~/Documents/Accounting/relances and return its path."""
    with db.session() as session:
        try:
            data = service.reminder_pdf(session, body.contact_id, body.as_of)
        except (LedgerError, ValueError) as e:
            raise fail(e) from e
    out_dir = Path.home() / "Documents" / "Accounting" / "relances"
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"relance-{body.contact_id}-{body.as_of}.pdf"
    path.write_bytes(data)
    return str(path)
