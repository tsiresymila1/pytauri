"""Budget commands (module on when the `budget` parameter is true)."""

from datetime import date
from typing import Any, Optional

from pydantic import BaseModel

from accounting import db
from accounting.api.common import command, fail
from accounting.errors import LedgerError
from accounting.services import budget as budget_service


class BudgetIn(BaseModel):
    year: int
    lines: list[dict[str, Any]]


class YearIn(BaseModel):
    year: Optional[int] = None


@command(perm="write")
def save_budget(body: BudgetIn) -> int:
    try:
        with db.session() as s:
            return budget_service.save_budget(s, body.year, body.lines)
    except LedgerError as e:
        raise fail(e) from e


@command(perm="read")
def budget_vs_actual(body: YearIn) -> dict[str, Any]:
    try:
        with db.session() as s:
            return budget_service.budget_vs_actual(s, body.year or date.today().year)
    except LedgerError as e:
        raise fail(e) from e


@command(perm="read")
def budget_grid(body: YearIn) -> dict[str, Any]:
    try:
        with db.session() as s:
            return budget_service.budget_grid(s, body.year or date.today().year)
    except LedgerError as e:
        raise fail(e) from e
