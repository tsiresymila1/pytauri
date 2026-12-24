"""Print a document of ~/Documents/Accounting on a printer, from the app."""

from pathlib import Path
from typing import Any, Optional

from anyio import to_thread
from pydantic import BaseModel

from accounting.api.common import command, fail
from accounting.errors import LedgerError
from accounting.services import printing


class PrintIn(BaseModel):
    path: str
    printer: Optional[str] = None


@command(perm="read")
def printers() -> dict[str, Any]:
    return printing.printers()


@command(perm="read")
async def print_file(body: PrintIn) -> None:
    """Print a PDF of ~/Documents/Accounting (only those files) on `printer`, or the default one."""
    target = Path(body.path).resolve()
    root = (Path.home() / "Documents" / "Accounting").resolve()
    if target.suffix.lower() != ".pdf" or (target != root and root not in target.parents):
        raise fail(LedgerError("only the PDF documents of ~/Documents/Accounting can be printed"))
    try:
        await to_thread.run_sync(printing.print_pdf, target, body.printer)
    except LedgerError as e:
        raise fail(e) from e
