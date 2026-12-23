"""Cash planning: the forecast by month, and the open receivables and payables."""

from datetime import date

from accounting import db
from accounting.api.common import command
from accounting.services import treasury as service


@command(perm="read")
def treasury() -> dict:
    with db.session() as s:
        return service.forecast(s, date.today().isoformat())


@command(perm="read")
def due_items() -> dict:
    with db.session() as s:
        return service.open_items(s, date.today().isoformat())
