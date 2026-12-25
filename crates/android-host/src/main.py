# ruff: noqa: ANN001, PLR0133
"""`__main__` of the app on Android. `lib.rs` replaces the `@NAMES@` below."""

import ctypes
import importlib
import logging
import os
import runpy
import sys
import traceback
from pathlib import Path

HOME = Path("@HOME@")
DEBUG = "@DEBUG@" == "True"
BACKGROUND = "@BACKGROUND@" == "True"
MODULE, FUNCTION = "@MODULE@", "@FUNCTION@"

_write = ctypes.CDLL("liblog.so").__android_log_write


class _Logcat:
    """Standard output and error, that Android drops, to logcat."""

    encoding = "utf-8"
    errors = "replace"

    def __init__(self, prio):
        self.prio, self.buf = prio, ""

    def write(self, text):
        self.buf += text
        while "\n" in self.buf:
            line, self.buf = self.buf.split("\n", 1)
            _write(self.prio, b"python", line.encode("utf-8", "replace")[:4000])
        return len(text)

    def flush(self):
        pass

    def isatty(self):
        return False

    def writable(self):
        return True


def _certificates():
    """The authorities trusted by Android, in one file for OpenSSL (`urllib`, `ssl`).

    Android keeps one file per authority, named for its own library: OpenSSL cannot
    look them up there. Written again when the system's change (an update).
    """
    system = Path("/apex/com.android.conscrypt/cacerts")  # Android 14
    if not system.is_dir():
        system = Path("/system/etc/security/cacerts")
    bundle = HOME / "cacert.pem"
    changed = system.stat().st_mtime
    if not bundle.is_file() or bundle.stat().st_mtime != changed:
        end = "-----END CERTIFICATE-----"
        texts = (p.read_text("utf-8", "replace") for p in sorted(system.iterdir()))
        # after the certificate, the files describe it in plain text
        bundle.write_text("".join(t.split(end)[0] + end + "\n" for t in texts))
        os.utime(bundle, (changed, changed))
    os.environ.setdefault("SSL_CERT_FILE", str(bundle))


sys.stdout, sys.stderr = _Logcat(4), _Logcat(5)
os.environ.setdefault("HOME", str(HOME))
(HOME / "tmp").mkdir(exist_ok=True)
os.environ.setdefault("TMPDIR", str(HOME / "tmp"))
logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
try:
    _certificates()
except OSError as e:
    logging.warning("no system certificates for ssl: %s", e)

dev = HOME / "dev" / "main.py"
if BACKGROUND:
    if DEBUG and dev.is_file():  # the code of `android dev`
        sys.path[:0] = [str(dev.parent), str(HOME / "dev-site")]
        runner = runpy.run_path(str(dev), run_name="runner")
        runner["load_libraries"](HOME / "dev-site")
    importlib.import_module(MODULE)  # declares the tasks
    sys.exit(importlib.import_module("pytauri_wheel.background").main())
else:
    try:
        if DEBUG and dev.is_file():  # `pytauri-next android dev`
            runpy.run_path(str(dev), run_name="__main__")
            code = 0
        else:
            code = getattr(importlib.import_module(MODULE), FUNCTION)()
    except Exception as e:
        # shown by the activity: there is no terminal to read it in. The error first, then the
        # lines of code that led to it, without those of Python and of `dev` itself
        frames = traceback.extract_tb(e.__traceback__)
        site = "/site-packages/"
        mine = [
            f
            for f in frames
            if not f.filename.startswith(("<", str(dev)))
            and (site in f.filename or not f.filename.startswith(str(HOME / "python")))
            and "pytauri_next_cli" not in f.filename
        ]
        places = [
            f"{f.filename.removeprefix(str(dev.parent) + '/').rpartition(site)[2]}:{f.lineno}\n    {f.line}"
            for f in reversed(mine or frames)
        ]
        error = "".join(traceback.format_exception_only(type(e), e)).strip()
        (HOME / "crash.txt").write_text("\n\n".join([error, *places]), "utf-8")
        raise
    sys.exit(code)
