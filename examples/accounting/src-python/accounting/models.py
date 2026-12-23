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
    journal: str = Field(default="OD", index=True, max_length=3)
    """Journal code: VT sales, AC purchases, BQ bank, OD miscellaneous."""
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
    letter: Optional[str] = Field(default=None, index=True, max_length=4)
    """Lettrage: lines of a third that cancel each other share a letter."""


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
    kind: str = Field(default="invoice", index=True)
    """"invoice", or "credit" (an avoir, which refers to the invoice it cancels)."""
    refers_to: Optional[int] = Field(default=None, foreign_key="invoice.id")
    credited: bool = False
    """The invoice is cancelled by a credit note (nothing left to collect)."""


class Quote(SQLModel, table=True):
    """A quote (devis): can be turned into an invoice."""

    id: Optional[int] = Field(default=None, primary_key=True)
    number: str = Field(index=True, unique=True)
    contact_id: int = Field(foreign_key="contact.id", index=True)
    date: str = Field(index=True)
    valid_until: str
    status: str = Field(default="draft", index=True)
    """"draft", "sent", "accepted", "refused", "invoiced"."""
    total_ht: int
    total_vat: int
    total_ttc: int
    invoice_id: Optional[int] = Field(default=None, foreign_key="invoice.id")


class QuoteLine(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    quote_id: int = Field(foreign_key="quote.id", index=True)
    description: str
    quantity: int = 1
    unit_price: int
    vat_rate: int = 20


class Asset(SQLModel, table=True):
    """A fixed asset, depreciated straight-line over `years` (full-year convention)."""

    id: Optional[int] = Field(default=None, primary_key=True)
    label: str
    acquired: str = Field(index=True)
    cost: int
    years: int
    account_code: str = "2183"


class AssetDepreciation(SQLModel, table=True):
    """The depreciation booked for one asset and one year (prevents booking it twice)."""

    id: Optional[int] = Field(default=None, primary_key=True)
    asset_id: int = Field(foreign_key="asset.id", index=True)
    year: str = Field(index=True, max_length=4)
    amount: int
    entry_id: Optional[int] = Field(default=None, foreign_key="entry.id")


class InvoiceLine(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    invoice_id: int = Field(foreign_key="invoice.id", index=True)
    description: str
    quantity: int = 1
    unit_price: int  # cents, excluding VAT
    vat_rate: int = 20  # percent


class Company(SQLModel, table=True):
    """The seller: one row (id 1), printed on invoices."""

    id: Optional[int] = Field(default=1, primary_key=True)
    name: str = ""
    address: str = ""
    siret: str = ""
    vat_number: str = ""
    email: str = ""
    iban: str = ""
    legal_mention: str = "Indemnité forfaitaire de 40 € pour frais de recouvrement en cas de retard de paiement (art. L441-10 C. com.)."


class BankLine(SQLModel, table=True):
    """A line of the bank statement, matched to a journal line of account 512 when found."""

    id: Optional[int] = Field(default=None, primary_key=True)
    date: str = Field(index=True)
    label: str
    amount: int  # signed cents: + received, - paid
    matched_line_id: Optional[int] = Field(
        default=None, foreign_key="line.id", unique=True
    )


class User(SQLModel, table=True):
    """An account of the file. Roles: admin (everything), accountant (writes), reader (reads)."""

    id: Optional[int] = Field(default=None, primary_key=True)
    username: str = Field(index=True, unique=True, max_length=32)
    full_name: str = ""
    role: str = "reader"
    password_hash: str = ""
    active: bool = True
