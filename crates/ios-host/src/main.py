# ruff: noqa: ANN001, PLR0133
"""`__main__` of the app on iOS. `lib.rs` replaces the `@NAMES@` below."""

import importlib
import logging
import os
import runpy
import sys
import traceback
from pathlib import Path

WORK = Path("@WORK@")
DEBUG = "@DEBUG@" == "True"
MODULE, FUNCTION = "@MODULE@", "@FUNCTION@"


class _Output:
    """Standard output and error for `pytauri-next ios run`: Python has them in the logs."""

    encoding = "utf-8"
    errors = "replace"

    def __init__(self, fd, logs):
        self.file = open(fd, "w", 1, "utf-8", "replace", closefd=False)  # noqa: SIM115
        self.logs = logs

    def write(self, text):
        self.file.write(text)
        if not DEBUG:
            self.logs.write(text)
        return len(text)

    def flush(self):
        self.file.flush()

    def isatty(self):
        return False

    def writable(self):
        return True


sys.stdout, sys.stderr = _Output(1, sys.stdout), _Output(2, sys.stderr)
logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
try:  # OpenSSL cannot read the authorities trusted by iOS
    import certifi

    os.environ.setdefault("SSL_CERT_FILE", certifi.where())
except ImportError:
    pass

dev = WORK / "dev" / "main.py"
try:
    if DEBUG and dev.is_file():  # `pytauri-next ios dev`
        runpy.run_path(str(dev), run_name="__main__")
        code = 0
    else:
        code = getattr(importlib.import_module(MODULE), FUNCTION)()
except Exception as e:
    # shown by the app: there is no terminal to read it in. The error first, then the
    # lines of code that led to it, without those of Python and of `dev` itself
    frames = traceback.extract_tb(e.__traceback__)
    site = "/site-packages/"
    mine = [
        f
        for f in frames
        if not f.filename.startswith(("<", str(dev)))
        and (site in f.filename or not f.filename.startswith(sys.prefix))
        and "pytauri_next_cli" not in f.filename
    ]
    places = [
        f"{f.filename.removeprefix(str(dev.parent) + '/').rpartition(site)[2]}:{f.lineno}\n    {f.line}"
        for f in reversed(mine or frames)
    ]
    error = "".join(traceback.format_exception_only(type(e), e)).strip()
    (WORK / "crash.txt").write_text("\n\n".join([error, *places]), "utf-8")
    raise
sys.exit(code)
