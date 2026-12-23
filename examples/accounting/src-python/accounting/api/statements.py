"""Account statements (relevés) of a customer or supplier."""

from typing import Any

from pydantic import BaseModel

from accounting import db
from accounting.api.common import command, fail
from accounting.errors import LedgerError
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
