"""The pytauri commands, one module per domain. Importing them registers the commands."""

from accounting.api import bank, files, invoices, journal, reference, reports
from accounting.api.common import commands

__all__ = ["bank", "commands", "files", "invoices", "journal", "reference", "reports"]
