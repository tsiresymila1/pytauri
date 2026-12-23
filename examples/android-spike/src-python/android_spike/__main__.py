# Spike: prove CPython runs inside the Android process.
# Android discards stdout/stderr, so the result goes to logcat (tag PYTAURI_SPIKE)
# through liblog, and to a file in the app's files dir as a fallback.
import ctypes
import os
import platform
import sys

msg = f"python {sys.version.split()[0]} on {platform.system()} {platform.machine()}, prefix={sys.prefix}"
try:
    liblog = ctypes.CDLL("liblog.so")
    liblog.__android_log_write(4, b"PYTAURI_SPIKE", f"OK {msg}".encode())
except OSError as err:
    msg += f" (liblog unavailable: {err})"

with open(os.path.join(sys.prefix, "spike.log"), "w") as f:
    f.write(f"OK {msg}\n")
