"""Errors and the date rule shared by every service."""

import re
from datetime import date as _date


class LedgerError(Exception):
    """A rule the user must fix (shown as is in the UI)."""


DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def check_date(value: str) -> str:
    if not DATE.match(value):
        raise LedgerError(f"date must be YYYY-MM-DD, got {value!r}")
    try:
        _date.fromisoformat(value)
    except ValueError:
        raise LedgerError(f"{value!r} is not a real day") from None
    return value
