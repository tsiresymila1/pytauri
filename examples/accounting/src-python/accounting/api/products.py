"""The catalogue: items with a default price and VAT, picked when writing invoices and quotes."""

from typing import Any, Optional

from pydantic import BaseModel
from sqlmodel import select

from accounting import db
from accounting.api.common import command, fail
from accounting.errors import LedgerError
from accounting.models import Product


class ProductIn(BaseModel):
    id: Optional[int] = None
    code: str
    label: str
    unit_price: int
    vat_rate: int = 20
    unit: str = "unité"


class ProductRef(BaseModel):
    id: int


@command(perm="read")
def products() -> list[dict[str, Any]]:
    with db.session() as s:
        return [p.model_dump() for p in s.exec(select(Product).order_by(Product.code))]


@command(perm="write")
def product_save(body: ProductIn) -> dict[str, Any]:
    if not body.code.strip() or not body.label.strip():
        raise fail(LedgerError("a product needs a code and a label"))
    if body.unit_price < 0 or not 0 <= body.vat_rate <= 100:
        raise fail(LedgerError("invalid price or VAT rate"))
    with db.write_lock, db.session() as s:
        clash = s.exec(select(Product).where(Product.code == body.code.strip())).first()
        if clash is not None and clash.id != body.id:
            raise fail(LedgerError(f"the code {body.code.strip()} is already used"))
        p = s.get(Product, body.id) if body.id else None
        if p is None:
            p = Product()
        p.code = body.code.strip()
        p.label = body.label.strip()
        p.unit_price = body.unit_price
        p.vat_rate = body.vat_rate
        p.unit = body.unit.strip() or "unité"
        s.add(p)
        s.commit()
        s.refresh(p)
        return p.model_dump()


@command(perm="write")
def product_delete(body: ProductRef) -> None:
    with db.write_lock, db.session() as s:
        p = s.get(Product, body.id)
        if p is not None:
            s.delete(p)
            s.commit()
