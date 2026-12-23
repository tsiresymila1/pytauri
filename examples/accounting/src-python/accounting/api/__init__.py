"""The pytauri commands, one module per domain. Importing them registers the commands."""

from accounting.api import (
    assets,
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
