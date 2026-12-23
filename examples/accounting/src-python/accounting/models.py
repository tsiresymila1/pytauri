"""Tables. Money is an integer number of cents; dates are ISO strings (sortable)."""

from typing import Optional

from sqlmodel import Field, SQLModel

KINDS = ("asset", "liability", "equity", "revenue", "expense")


class Account(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    code: str = Field(index=True, unique=True, max_length=10)
    name: str
    kind: str = Field(index=True)


class Contact(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    name: str = Field(index=True)
    is_customer: bool = True
    is_supplier: bool = False
    email: str = ""
    tax_id: str = ""


class Entry(SQLModel, table=True):
    """A journal entry: its lines must balance (sum of debits == sum of credits)."""

    id: Optional[int] = Field(default=None, primary_key=True)
    date: str = Field(index=True)
    label: str
    reference: str = ""
    kind: str = Field(default="normal", index=True)
    """"normal", or "closing" (year-end transfer of the result: not part of the P&L)."""


class FiscalYear(SQLModel, table=True):
    year: str = Field(primary_key=True, max_length=4)
    closed: bool = False


class Line(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    entry_id: int = Field(foreign_key="entry.id", index=True)
    account_id: int = Field(foreign_key="account.id", index=True)
    debit: int = 0
    credit: int = 0


class Invoice(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    number: str = Field(index=True, unique=True)
    contact_id: int = Field(foreign_key="contact.id", index=True)
    date: str = Field(index=True)
    due: str
    total_ht: int
    total_vat: int
    total_ttc: int
    paid: bool = Field(default=False, index=True)
    entry_id: Optional[int] = Field(default=None, foreign_key="entry.id")
    payment_entry_id: Optional[int] = Field(default=None, foreign_key="entry.id")


class InvoiceLine(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    invoice_id: int = Field(foreign_key="invoice.id", index=True)
    description: str
    quantity: int = 1
    unit_price: int  # cents, excluding VAT
    vat_rate: int = 20  # percent
