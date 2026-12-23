# Spike: prove CPython runs inside the Android process, then probe pytauri's
# pure/native Python deps one by one. Android discards stdout/stderr, so every
# result goes to logcat (tag PYTAURI_SPIKE) through liblog, and to spike.log.
import ctypes
import importlib.metadata
import os
import platform
import sys
import traceback

lines = [f"python {sys.version.split()[0]} on {platform.system()} {platform.machine()}, prefix={sys.prefix}"]

def probe(name, fn):
    try:
        lines.append(f"OK {name}: {fn()}")
    except BaseException as err:  # noqa: BLE001 - spike: report everything
        lines.append(f"ERR {name}: {type(err).__name__}: {err}")
        lines.extend("  " + l for l in traceback.format_exc().splitlines()[-6:])

def _pydantic():
    from pydantic import TypeAdapter
    import pydantic_core
    return f"pydantic_core {pydantic_core.__version__}, {TypeAdapter(int).validate_python('3')}"

def _anyio():
    import anyio

    async def go():
        await anyio.sleep(0)
        return "ran"

    return f"anyio {importlib.metadata.version("anyio")}, {anyio.run(go)}"

# ponytail: spike shortcut, preload OpenSSL sonames so _ssl/_hashlib resolve.
# Production: ship libssl_python.so/libcrypto_python.so in jniLibs next to libpython.
def _openssl():
    for so in ("libcrypto_python.so", "libssl_python.so"):
        ctypes.CDLL(os.path.join(sys.prefix, "lib", so), mode=ctypes.RTLD_GLOBAL)
    import ssl, hashlib
    return f"{ssl.OPENSSL_VERSION}, sha256={hashlib.sha256(b'x').hexdigest()[:8]}"

probe("openssl", _openssl)
probe("pydantic", _pydantic)
probe("anyio._backends._asyncio", lambda: importlib.import_module("anyio._backends._asyncio") and "ok")
probe("anyio", _anyio)

try:
    liblog = ctypes.CDLL("liblog.so")
    for line in lines:
        liblog.__android_log_write(4, b"PYTAURI_SPIKE", line.encode())
except OSError as err:
    lines.append(f"liblog unavailable: {err}")

with open(os.path.join(sys.prefix, "spike.log"), "w") as f:
    f.write("\n".join(lines) + "\n")
