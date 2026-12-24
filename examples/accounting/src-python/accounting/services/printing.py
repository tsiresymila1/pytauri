"""Printing a PDF straight to a printer: no file manager, no print window (A4 documents)."""

import os
import subprocess
import sys
from pathlib import Path

from accounting.errors import LedgerError


def printers() -> dict:
    """The printers the system knows, and the default one. Windows: the default only."""
    if sys.platform == "win32":
        return {"default": None, "printers": []}
    names, default = [], None
    try:
        names = subprocess.run(["lpstat", "-e"], capture_output=True, text=True, timeout=5).stdout.split()
        line = subprocess.run(["lpstat", "-d"], capture_output=True, text=True, timeout=5).stdout
        if ":" in line:
            default = line.split(":", 1)[1].strip() or None
    except (OSError, subprocess.TimeoutExpired):
        pass
    return {"default": default, "printers": names}


def print_pdf(path: Path, printer: str | None) -> None:
    """Send the PDF to `printer` (or the default one)."""
    if not path.is_file():
        raise LedgerError("the document is missing: print it again from the list")
    if sys.platform == "win32":
        os.startfile(str(path), "print")  # the default printer, through the PDF handler
        return
    cmd = ["lp"] + (["-d", printer] if printer else []) + [str(path)]
    try:
        done = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise LedgerError(f"printing failed: {e}") from e
    if done.returncode != 0:
        raise LedgerError(done.stderr.strip() or "printing failed: no printer answered")
