"""Settlements (règlements): money in from customers, out to suppliers and refunds."""

from typing import Any, Optional

from pydantic import BaseModel
from sqlmodel import select

from accounting import db
from accounting.api.common import command
from accounting.models import Contact, Payment


class YearOpt(BaseModel):
    year: Optional[str] = None


@command(perm="read")
def payments(body: YearOpt) -> list[dict[str, Any]]:
    with db.session() as s:
        q = select(Payment).order_by(Payment.date.desc(), Payment.id.desc())
        if body.year:
            q = q.where(Payment.date >= f"{body.year}-01-01", Payment.date < f"{int(body.year) + 1}-01-01")
        names = {c.id: c.name for c in s.exec(select(Contact))}
        return [
            {**p.model_dump(), "third": names.get(p.contact_id, "?")}
            for p in s.exec(q)
        ]
