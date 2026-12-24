"""Backups: a zip of the database and the supporting documents. A restore applies at the next start."""

import base64
import io
import zipfile
from datetime import datetime
from pathlib import Path

from pydantic import BaseModel

from accounting import db
from accounting.api.common import command, fail
from accounting.errors import LedgerError

BACKUP_DIR = Path.home() / "Documents" / "Accounting" / "sauvegardes"
DOCS = Path.home() / "Documents" / "Accounting" / "justificatifs"
MAX_RESTORE = 200 * 1024 * 1024


class RestoreIn(BaseModel):
    data: str
    """The zip file, base64."""


@command(perm="admin")
def backup_create() -> str:
    """Write a zip (database and justificatifs) in ~/Documents/Accounting/sauvegardes and return its path."""
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    target = BACKUP_DIR / f"accounting-{stamp}.zip"
    tmp = BACKUP_DIR / f".{stamp}.sqlite"
    try:
        db.backup_to(tmp)
        with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as z:
            z.write(tmp, "accounting.sqlite")
            if DOCS.is_dir():
                for f in DOCS.rglob("*"):
                    if f.is_file():
                        z.write(f, f"justificatifs/{f.relative_to(DOCS).as_posix()}")
    finally:
        tmp.unlink(missing_ok=True)
    return str(target)


@command(perm="admin")
def backup_restore(body: RestoreIn) -> dict:
    """Stage a backup: it replaces the data the next time the app starts. Nothing changes now."""
    try:
        raw = base64.b64decode(body.data, validate=True)
    except ValueError as e:
        raise fail(LedgerError("the file could not be read")) from e
    if len(raw) > MAX_RESTORE:
        raise fail(LedgerError("the backup is too big"))
    try:
        z = zipfile.ZipFile(io.BytesIO(raw))
    except zipfile.BadZipFile as e:
        raise fail(LedgerError("this is not a backup (zip) of the app")) from e
    names = z.namelist()
    if "accounting.sqlite" not in names:
        raise fail(LedgerError("this backup has no database"))
    for name in names:
        if name.startswith("justificatifs/") and not name.endswith("/"):
            # documents go back to their folder, never outside it
            target = (DOCS.parent / name).resolve()
            if DOCS.parent.resolve() not in target.parents:
                raise fail(LedgerError("the backup has an unsafe path"))
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(z.read(name))
    pending = db.pending_restore_path()
    pending.write_bytes(z.read("accounting.sqlite"))
    return {"ok": True, "restart": True}
