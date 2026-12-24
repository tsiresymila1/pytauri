"""Supporting documents (justificatifs), and the images of the app: logo and profile photo."""

import base64
import re
from datetime import date as _date
from pathlib import Path

from accounting.errors import LedgerError

MAX_BYTES = 15 * 1024 * 1024
IMAGE_TYPES = ("image/png", "image/jpeg")
DOC_EXT = (".pdf", ".png", ".jpg", ".jpeg", ".webp", ".heic", ".tif", ".tiff")


def decode_data_url(data: str, allowed: tuple[str, ...]) -> str:
    """Check a data URL ("data:image/png;base64,...") and return it, size-limited."""
    head = data.split(",", 1)[0] if "," in data else ""
    if not any(head.startswith(f"data:{t};base64") for t in allowed):
        raise LedgerError("the image must be a PNG or a JPEG")
    if len(data) > 1_500_000:
        raise LedgerError("the image is too big (1,5 Mo max): reduce it first")
    return data


def image_bytes(data_url: str) -> bytes:
    return base64.b64decode(data_url.split(",", 1)[1])


def safe_name(name: str) -> str:
    base = Path(name).name
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", base).strip("._")
    return cleaned or "document"


def save_supporting_document(data_b64: str, filename: str, date: str) -> Path:
    """Write a justificatif under ~/Documents/Accounting/justificatifs/<year>/ and return its path."""
    name = safe_name(filename)
    if not name.lower().endswith(DOC_EXT):
        raise LedgerError("a document must be a PDF or an image (PNG, JPEG, WEBP, HEIC, TIFF)")
    try:
        raw = base64.b64decode(data_b64, validate=True)
    except ValueError as e:
        raise LedgerError("the file could not be read") from e
    if not raw:
        raise LedgerError("the file is empty")
    if len(raw) > MAX_BYTES:
        raise LedgerError("the file is too big (15 Mo max)")
    year = date[:4] if date[:4].isdigit() else str(_date.today().year)
    folder = Path.home() / "Documents" / "Accounting" / "justificatifs" / year
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{date}-{name}"
    counter = 1
    while path.exists():
        path = folder / f"{date}-{counter}-{name}"
        counter += 1
    path.write_bytes(raw)
    return path
