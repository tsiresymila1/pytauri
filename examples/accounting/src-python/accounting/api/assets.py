"""Fixed assets: list, create, book the year's depreciation."""

from typing import Any

from pydantic import BaseModel
from sqlmodel import select

from accounting import db
from accounting.api.common import commands, fail
from accounting.errors import LedgerError
from accounting.models import Asset
from accounting.services import assets as service


class AssetIn(BaseModel):
    label: str
    acquired: str
    cost: int
    years: int
    account_code: str = "2183"


class YearIn(BaseModel):
    year: str


@commands.command()
def assets() -> list[dict[str, Any]]:
    with db.session() as session:
        return [
            {**a.model_dump(), "yearly": a.cost // a.years}
            for a in session.exec(select(Asset).order_by(Asset.acquired))
        ]


@commands.command()
def asset_create(body: AssetIn) -> dict[str, Any]:
    try:
        with db.write_lock, db.session() as session:
            return service.create_asset(
                session,
                body.label,
                body.acquired,
                body.cost,
                body.years,
                body.account_code,
            ).model_dump()
    except LedgerError as e:
        raise fail(e) from e


@commands.command()
def depreciation_book(body: YearIn) -> dict[str, Any]:
    """Book the depreciation of the year (once per asset)."""
    try:
        with db.write_lock, db.session() as session:
            return {"entries": service.book_depreciation(session, body.year)}
    except LedgerError as e:
        raise fail(e) from e
