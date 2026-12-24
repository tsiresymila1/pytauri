"""Analytical accounting commands (module on when the `analytics` parameter is true)."""

from typing import Any, Optional

from pydantic import BaseModel

from accounting import db
from accounting.api.common import command, fail
from accounting.errors import LedgerError
from accounting.services import analytics as an


class AxisIn(BaseModel):
    code: str
    name: str


class SectionIn(BaseModel):
    axis: str
    code: str
    name: str


class AllocateIn(BaseModel):
    line_id: int
    axis: str
    parts: list[dict[str, Any]]


class ReportIn(BaseModel):
    axis: str
    year: Optional[str] = None


@command(perm="admin")
def create_axis(body: AxisIn) -> dict[str, Any]:
    try:
        with db.session() as s:
            return an.create_axis(s, body.code, body.name).model_dump()
    except LedgerError as e:
        raise fail(e) from e


@command(perm="admin")
def create_section(body: SectionIn) -> dict[str, Any]:
    try:
        with db.session() as s:
            return an.create_section(s, body.axis, body.code, body.name).model_dump()
    except LedgerError as e:
        raise fail(e) from e


@command(perm="write")
def allocate_line(body: AllocateIn) -> int:
    try:
        with db.session() as s:
            return an.allocate(s, body.line_id, body.axis, body.parts)
    except LedgerError as e:
        raise fail(e) from e


@command(perm="read")
def section_report(body: ReportIn) -> dict[str, Any]:
    try:
        with db.session() as s:
            return an.section_report(s, body.axis, body.year)
    except LedgerError as e:
        raise fail(e) from e


@command(perm="read")
def list_axes() -> list[dict[str, Any]]:
    try:
        with db.session() as s:
            return an.list_axes(s)
    except LedgerError as e:
        raise fail(e) from e
