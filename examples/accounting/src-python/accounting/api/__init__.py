"""The pytauri commands, one module per domain. Importing them registers the commands."""

from accounting.api import (
    assets,
    auth,
    bank,
    files,
    invoices,
    journal,
    lettering,
    payments,
    payroll,
    products,
    purchases,
    quotes,
    reference,
    reminders,
    reports,
    statements,
    treasury,
)
from accounting.api.common import commands

__all__ = [
    "assets",
    "auth",
    "bank",
    "commands",
    "files",
    "invoices",
    "journal",
    "lettering",
    "payments",
    "payroll",
    "products",
    "purchases",
    "quotes",
    "reference",
    "reminders",
    "reports",
    "statements",
    "treasury",
]
