"""Lettrage: open lines of a third, letter them, unletter, list the lettered groups."""

from typing import Any, Optional

from pydantic import BaseModel

from accounting import db
from accounting.api.common import command, fail
from accounting.errors import LedgerError
from accounting.services import lettering as service


class OpenLinesIn(BaseModel):
    account: str = "411"
    contact_id: Optional[int] = None


class LetterIn(BaseModel):
    line_ids: list[int]


class UnletterIn(BaseModel):
    letter: str


@command(perm="read")
def lettering_open(body: OpenLinesIn) -> list[dict[str, Any]]:
    with db.session() as session:
        try:
            return service.open_lines(session, body.account, body.contact_id)
        except LedgerError as e:
            raise fail(e) from e


@command(perm="write")
def lettering_letter(body: LetterIn) -> str:
    try:
        with db.write_lock, db.session() as session:
            return service.letter(session, body.line_ids)
    except LedgerError as e:
        raise fail(e) from e


@command(perm="write")
def lettering_unletter(body: UnletterIn) -> int:
    try:
        with db.write_lock, db.session() as session:
            return service.unletter(session, body.letter)
    except LedgerError as e:
        raise fail(e) from e


@command(perm="read")
def lettering_list(body: OpenLinesIn) -> list[dict[str, Any]]:
    with db.session() as session:
        try:
            return service.lettered(session, body.account)
        except LedgerError as e:
            raise fail(e) from e
