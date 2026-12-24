"""French VAT return (CA3) command. The figures follow the official notice; see services/tax_fr.py."""

from typing import Any

from pydantic import BaseModel

from accounting import db
from accounting.api.common import command, fail
from accounting.errors import LedgerError
from accounting.services import tax_fr


class Ca3In(BaseModel):
    start: str
    end: str
    refund_requested: int = 0
    carried_credit: int = 0
    excise_credit: int = 0
    taxes_assimilees: int = 0


@command(perm="read")
def ca3_fr(body: Ca3In) -> dict[str, Any]:
    try:
        with db.session() as s:
            r = tax_fr.ca3(
                s,
                body.start,
                body.end,
                refund_requested=body.refund_requested,
                carried_credit=body.carried_credit,
                excise_credit=body.excise_credit,
                taxes_assimilees=body.taxes_assimilees,
            )
            return {"start": r.start, "end": r.end, "lines": r.lines, "unconfirmed": r.unconfirmed}
    except LedgerError as e:
        raise fail(e) from e
