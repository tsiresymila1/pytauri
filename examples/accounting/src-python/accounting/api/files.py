"""Show a file of ~/Documents/Accounting in the file manager."""

import sys
from pathlib import Path

from anyio import run_process
from pydantic import BaseModel

from accounting.api.common import command, fail
from accounting.errors import LedgerError


class PathIn(BaseModel):
    path: str


@command(perm="read")
async def reveal(body: PathIn) -> None:
    """Show a file of ~/Documents/Accounting in the file manager."""

    target = Path(body.path).resolve()
    root = Path.home() / "Documents" / "Accounting"
    if target != root and root not in target.parents:
        raise fail(LedgerError("only files of ~/Documents/Accounting can be shown"))
    if sys.platform == "darwin":
        await run_process(["open", "-R", str(target)])
    elif sys.platform == "win32":
        await run_process(["explorer", f"/select,{target}"], check=False)
    else:
        await run_process(["xdg-open", str(target.parent)])


@command(perm="read")
def documents_dir() -> str:
    """The folder of the exports and invoices (created when missing)."""
    root = Path.home() / "Documents" / "Accounting"
    root.mkdir(parents=True, exist_ok=True)
    return str(root)
