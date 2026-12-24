"""Settlements (règlements): money in from customers, out to suppliers and refunds."""

from typing import Any, Optional

from pydantic import BaseModel
from sqlmodel import func, select

from accounting import db
from accounting.api.common import PageOpt, command, paginate
from accounting.models import Contact, Payment


class YearOpt(PageOpt):
    year: Optional[str] = None


@command(perm="read")
def payments(body: YearOpt) -> dict[str, Any]:
    """One page of settlements (latest first)."""
    with db.session() as s:
        q = select(Payment).order_by(Payment.date.desc(), Payment.id.desc())
        if body.year:
            q = q.where(Payment.date >= f"{body.year}-01-01", Payment.date < f"{int(body.year) + 1}-01-01")
        rows, total = paginate(s, q, body.page, body.size)
        names = {c.id: c.name for c in s.exec(select(Contact))}
        # totals of the whole list (the year), not of the page
        sums = {}
        for direction in ("in", "out"):
            sq = select(func.coalesce(func.sum(Payment.amount), 0)).where(Payment.direction == direction)
            if body.year:
                sq = sq.where(Payment.date >= f"{body.year}-01-01", Payment.date < f"{int(body.year) + 1}-01-01")
            sums[direction] = int(s.exec(sq).one())
        return {
            "rows": [{**p.model_dump(), "third": names.get(p.contact_id, "?")} for p in rows],
            "total": total,
            "in_total": sums["in"],
            "out_total": sums["out"],
        }
