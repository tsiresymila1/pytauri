"""Multi-currency commands (module on when the `multi_currency` parameter is true)."""

from typing import Any, Optional

from pydantic import BaseModel

from accounting import db
from accounting.api.common import command, fail
from accounting.errors import LedgerError
from accounting.services import currency as cur


class RateIn(BaseModel):
    currency: str
    day: str
    rate: float


class RevalueIn(BaseModel):
    currency: str
    day: str


@command(perm="write")
def set_exchange_rate(body: RateIn) -> dict[str, Any]:
    try:
        with db.session() as s:
            row = cur.set_rate(s, body.currency, body.day, body.rate)
            return {"currency": row.currency, "day": row.day, "rate": row.rate_micro / cur.MICRO}
    except LedgerError as e:
        raise fail(e) from e


@command(perm="write")
def revalue_currency(body: RevalueIn) -> Optional[int]:
    try:
        with db.session() as s:
            return cur.revalue(s, body.day, body.currency)
    except LedgerError as e:
        raise fail(e) from e


@command(perm="read")
def exchange_rates() -> list[dict[str, Any]]:
    with db.session() as s:
        return cur.list_rates(s)


class ReverseIn(BaseModel):
    year: str


@command(perm="write")
def reverse_revaluations(body: ReverseIn) -> int:
    try:
        with db.write_lock, db.session() as s:
            return cur.reverse_revaluations(s, body.year)
    except LedgerError as e:
        raise fail(e) from e
