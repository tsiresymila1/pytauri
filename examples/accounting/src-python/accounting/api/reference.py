"""Accounts, contacts and the company identity."""

from typing import Any, Optional

from pydantic import BaseModel
from sqlmodel import select

from accounting import db
from accounting.api.common import command, fail
from accounting.errors import LedgerError
from accounting.models import Account, Company, Contact
from accounting.services import accounts as accounts_service


class ContactIn(BaseModel):
    id: Optional[int] = None
    name: str
    is_customer: bool = True
    is_supplier: bool = False
    email: str = ""
    tax_id: str = ""


@command(perm="read")
def accounts() -> list[dict[str, Any]]:
    with db.session() as s:
        return [a.model_dump() for a in s.exec(select(Account).order_by(Account.code))]


@command(perm="read")
def contacts() -> list[dict[str, Any]]:
    with db.session() as s:
        return [c.model_dump() for c in s.exec(select(Contact).order_by(Contact.name))]


@command(perm="write")
def contact_save(body: ContactIn) -> dict[str, Any]:
    try:
        with db.write_lock, db.session() as s:
            contact = s.get(Contact, body.id) if body.id else None
            if contact is None:
                contact = Contact()
            if not body.name.strip():
                raise LedgerError("a contact needs a name")
            for field, value in body.model_dump(exclude={"id"}).items():
                setattr(
                    contact, field, value.strip() if isinstance(value, str) else value
                )
            s.add(contact)
            s.commit()
            s.refresh(contact)
            return contact.model_dump()
    except LedgerError as e:
        raise fail(e) from e


class CompanyIn(BaseModel):
    name: str = ""
    address: str = ""
    siret: str = ""
    vat_number: str = ""
    email: str = ""
    iban: str = ""
    legal_mention: str = ""


@command(perm="read")
def company_get() -> dict[str, Any]:
    with db.session() as s:
        c = s.get(Company, 1) or Company()
        return c.model_dump()


@command(perm="write")
def company_save(body: CompanyIn) -> dict[str, Any]:
    with db.write_lock, db.session() as s:
        c = s.get(Company, 1) or Company(id=1)
        for field, value in body.model_dump().items():
            setattr(c, field, value.strip())
        s.add(c)
        s.commit()
        return c.model_dump()


class AccountIn(BaseModel):
    code: str
    name: str
    kind: str


@command(perm="write")
def account_save(body: AccountIn) -> dict[str, Any]:
    try:
        with db.write_lock, db.session() as session:
            return accounts_service.save_account(
                session, body.code, body.name, body.kind
            ).model_dump()
    except LedgerError as e:
        raise fail(e) from e
