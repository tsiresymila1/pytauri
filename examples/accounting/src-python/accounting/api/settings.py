"""Parameters of the company file: read by everyone, changed by administrators."""

from typing import Any

from accounting import db
from accounting.api.common import command, fail
from accounting.errors import LedgerError
from accounting.services import settings as settings_service


@command(perm="read")
def get_settings() -> dict[str, Any]:
    with db.session() as s:
        return settings_service.get_settings(s)


@command(perm="admin")
def save_settings(body: dict[str, str]) -> dict[str, Any]:
    try:
        with db.session() as s:
            return settings_service.save_settings(s, body)
    except LedgerError as e:
        raise fail(e) from e
