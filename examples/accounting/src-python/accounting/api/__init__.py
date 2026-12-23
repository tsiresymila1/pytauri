"""The pytauri commands, one module per domain. Importing them registers the commands."""

from accounting.api import (
    assets,
    auth,
    bank,
    files,
    invoices,
    journal,
    lettering,
    quotes,
    reference,
    reminders,
    reports,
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
    "quotes",
    "reference",
    "reminders",
    "reports",
]
