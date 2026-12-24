"""Logo of the company, profile photo, and supporting documents (justificatifs) kept as proof."""

from pathlib import Path
from typing import Any, Optional

from pydantic import BaseModel
from sqlmodel import select

from accounting import db
from accounting.api.common import command, fail, session
from accounting.errors import LedgerError
from accounting.models import Attachment, Company, User
from accounting.services import documents as service


class DataIn(BaseModel):
    data: str


class AttachmentIn(BaseModel):
    filename: str
    data: str
    """The file, base64 (no data URL prefix)."""
    date: str
    reference: str = ""
    label: str = ""


class AttachmentsOpt(BaseModel):
    year: Optional[str] = None


class IdIn(BaseModel):
    id: int


@command(perm="write")
def company_logo_save(body: DataIn) -> dict[str, Any]:
    try:
        data = service.decode_data_url(body.data, service.IMAGE_TYPES)
    except LedgerError as e:
        raise fail(e) from e
    with db.write_lock, db.session() as s:
        company = s.get(Company, 1) or Company(id=1)
        company.logo = data
        s.add(company)
        s.commit()
    return {"ok": True}


@command(perm="read")
def company_logo_remove() -> dict[str, Any]:
    with db.write_lock, db.session() as s:
        company = s.get(Company, 1)
        if company is not None:
            company.logo = ""
            s.add(company)
            s.commit()
    return {"ok": True}


@command(perm="read")
def profile_photo_save(body: DataIn) -> dict[str, Any]:
    """The signed-in user's own photo (any role)."""
    if session.user_id is None:
        raise fail(LedgerError("sign in first"))
    try:
        data = service.decode_data_url(body.data, service.IMAGE_TYPES)
    except LedgerError as e:
        raise fail(e) from e
    with db.write_lock, db.session() as s:
        user = s.get(User, session.user_id)
        if user is None:
            raise fail(LedgerError("sign in first"))
        user.photo = data
        s.add(user)
        s.commit()
    return {"ok": True}


@command(perm="write")
def attachment_add(body: AttachmentIn) -> dict[str, Any]:
    try:
        path = service.save_supporting_document(body.data, body.filename, body.date)
    except LedgerError as e:
        raise fail(e) from e
    with db.write_lock, db.session() as s:
        row = Attachment(date=body.date, reference=body.reference.strip(), label=body.label.strip(),
                         filename=path.name, path=str(path))
        s.add(row)
        s.commit()
        s.refresh(row)
        return row.model_dump()


@command(perm="read")
def attachments(body: AttachmentsOpt) -> list[dict[str, Any]]:
    with db.session() as s:
        q = select(Attachment).order_by(Attachment.date.desc(), Attachment.id.desc())
        if body.year:
            q = q.where(Attachment.date >= f"{body.year}-01-01", Attachment.date < f"{int(body.year) + 1}-01-01")
        return [a.model_dump() for a in s.exec(q)]


@command(perm="write")
def attachment_delete(body: IdIn) -> None:
    with db.write_lock, db.session() as s:
        row = s.get(Attachment, body.id)
        if row is None:
            return
        target = Path(row.path)
        root = (Path.home() / "Documents" / "Accounting" / "justificatifs").resolve()
        if target.resolve().is_relative_to(root) and target.is_file():
            target.unlink()
        s.delete(row)
        s.commit()
