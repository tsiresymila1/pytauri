"""Tables. Money is an integer number of cents; dates are ISO strings (sortable)."""

from typing import Optional

from sqlalchemy import UniqueConstraint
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
    currency: str = Field(default="", max_length=3)
    """Foreign currency of the line ('' = the company's base currency)."""
    fx_amount: int = 0
    """Amount in `currency` (cents), on the side given by debit or credit. 0 for base lines."""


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
    currency: str = Field(default="EUR", max_length=3)
    """ISO code of the invoice currency. Booked in EUR at `rate` (EUR per unit of currency)."""
    rate: float = 1.0
    total_ttc_fx: int = 0
    """TTC in the invoice currency (cents): what the customer sees."""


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
    currency: str = Field(default="EUR", max_length=3)
    rate: float = 1.0
    total_ttc_fx: int = 0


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
    logo: str = ""
    """The logo as a data URL (PNG or JPEG), printed at the top of the invoices."""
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
    photo: str = ""
    """The profile photo as a data URL (PNG or JPEG)."""


class Product(SQLModel, table=True):
    """A catalogue item: a default description, price and VAT for invoice and quote lines."""

    id: Optional[int] = Field(default=None, primary_key=True)
    code: str = Field(index=True, unique=True, max_length=20)
    label: str
    unit_price: int  # cents, VAT excluded
    vat_rate: int = 20
    unit: str = "unité"


class PurchaseInvoice(SQLModel, table=True):
    """A supplier invoice (achat), booked on the AC journal: expense / deductible VAT / supplier."""

    id: Optional[int] = Field(default=None, primary_key=True)
    number: str = Field(index=True)
    """The supplier's own invoice number."""
    contact_id: int = Field(foreign_key="contact.id", index=True)
    date: str = Field(index=True)
    due: str = Field(index=True)
    label: str
    account_code: str = Field(max_length=10)
    total_ht: int
    total_vat: int
    total_ttc: int
    paid: bool = Field(default=False, index=True)
    entry_id: Optional[int] = Field(default=None, foreign_key="entry.id")
    payment_entry_id: Optional[int] = Field(default=None, foreign_key="entry.id")
    currency: str = Field(default="EUR", max_length=3)
    rate: float = 1.0
    total_ttc_fx: int = 0


class Payment(SQLModel, table=True):
    """A settlement: money in (customer) or out (supplier, or a refund of a credit note)."""

    id: Optional[int] = Field(default=None, primary_key=True)
    date: str = Field(index=True)
    amount: int  # cents, EUR
    direction: str = Field(index=True)
    """"in" or "out"."""
    mode: str = "virement"
    """"virement", "cb", "cheque", "especes", "prelevement"."""
    contact_id: int = Field(foreign_key="contact.id", index=True)
    invoice_id: Optional[int] = Field(default=None, foreign_key="invoice.id")
    purchase_id: Optional[int] = Field(default=None, foreign_key="purchaseinvoice.id")
    label: str = ""
    entry_id: Optional[int] = Field(default=None, foreign_key="entry.id")


class Employee(SQLModel, table=True):
    """A salaried person. The contribution rates are entered by the user, per employee."""

    id: Optional[int] = Field(default=None, primary_key=True)
    name: str = Field(index=True)
    role: str = ""
    employee_rate: float = 0.0
    """Employee contributions, percent of the gross pay (to set from the payroll rules)."""
    employer_rate: float = 0.0
    """Employer contributions, percent of the gross pay."""
    withholding_rate: float = 0.0
    """Income tax withheld at source, percent of the gross pay."""


class Payslip(SQLModel, table=True):
    """A pay slip, booked on the OD journal: salary (641) and employer contributions (645) against net pay,
    contributions to pay (431) and withholding (4421). Settled in one payment with the bank."""

    id: Optional[int] = Field(default=None, primary_key=True)
    employee_id: int = Field(foreign_key="employee.id", index=True)
    period: str = Field(index=True, max_length=7)
    """The month paid, "YYYY-MM"."""
    date: str = Field(index=True)
    gross: int
    employee_charges: int
    employer_charges: int
    withholding: int
    net: int
    paid: bool = Field(default=False, index=True)
    entry_id: Optional[int] = Field(default=None, foreign_key="entry.id")
    payment_entry_id: Optional[int] = Field(default=None, foreign_key="entry.id")


class Attachment(SQLModel, table=True):
    """A supporting document (justificatif): a scan or photo of an invoice, receipt or statement,
    kept as proof. The file lives in ~/Documents/Accounting/justificatifs/<year>/."""

    id: Optional[int] = Field(default=None, primary_key=True)
    date: str = Field(index=True)
    reference: str = ""
    """What it proves: an invoice or supplier number, an entry reference, a bank line…"""
    label: str = ""
    filename: str
    path: str


class Setting(SQLModel, table=True):
    """One parameter of the company file (country, currency, modules). Values are text."""

    key: str = Field(primary_key=True, max_length=60)
    value: str = ""


class BudgetLine(SQLModel, table=True):
    """Budget of one revenue or expense account for one month of a year (cents)."""

    __table_args__ = (UniqueConstraint("year", "account_id", "month"),)
    id: Optional[int] = Field(default=None, primary_key=True)
    year: int = Field(index=True)
    account_id: int = Field(foreign_key="account.id", index=True)
    month: int  # 1..12
    amount: int = 0


class AnalyticAxis(SQLModel, table=True):
    """An analytical axis (project, department, activity...). Created by the company."""

    id: Optional[int] = Field(default=None, primary_key=True)
    code: str = Field(unique=True, max_length=20)
    name: str


class AnalyticSection(SQLModel, table=True):
    """A section of an axis (one project, one department...)."""

    __table_args__ = (UniqueConstraint("axis_id", "code"),)
    id: Optional[int] = Field(default=None, primary_key=True)
    axis_id: int = Field(foreign_key="analyticaxis.id", index=True)
    code: str = Field(max_length=20)
    name: str


class AnalyticAllocation(SQLModel, table=True):
    """Part of a journal line charged to a section. `amount` is signed like the line (debit − credit)."""

    id: Optional[int] = Field(default=None, primary_key=True)
    line_id: int = Field(foreign_key="line.id", index=True)
    section_id: int = Field(foreign_key="analyticsection.id", index=True)
    amount: int


class ExchangeRate(SQLModel, table=True):
    """Foreign units per 1 base unit, from `day` on (micro-units: 1.08 USD → 1_080_000)."""

    __table_args__ = (UniqueConstraint("currency", "day"),)
    id: Optional[int] = Field(default=None, primary_key=True)
    currency: str = Field(index=True, max_length=3)
    day: str = Field(index=True)  # ISO date
    rate_micro: int
