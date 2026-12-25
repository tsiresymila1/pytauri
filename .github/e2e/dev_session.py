"""A developer at work with `pytauri-next dev`, or `android dev` and `ios dev` on a device.

    python dev_session.py {desktop,android,ios}     (in a project made by `pytauri-next new app`)

It overwrites the app, then edits it like a person would, and checks what the app prints.
`CLI`: the directory of pytauri-next-cli. It uses the ports 5190 and 5191.
"""

import os
import re
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path

PHONE = sys.argv[1] if sys.argv[1] != "desktop" else ""
APP = Path("src-python/app")
INIT, SERVICES, CONFIG = APP / "__init__.py", APP / "services.py", APP / "app.toml"
PORT = 5190

SERVICES.write_text(
    """from pydantic import BaseModel
state = {"calls": 0}
class Person(BaseModel):
    name: str
def greeting(name: str) -> str:
    state["calls"] += 1
    return f"one {name}"
"""
)
INIT.write_text(
    """import asyncio
from pytauri_wheel import AppHandle, Commands, run
from app.services import Person, greeting, state
commands = Commands()
last = []
@commands.command()
async def greet(body: Person) -> str:
    text = greeting(body.name)
    if text != (last or [None])[-1]:
        last.append(text)
        print("CALL", text, "kept" if state["calls"] > 1 else "fresh")
    return text
async def ticker(_: AppHandle) -> None:
    print("TICK one")
    await asyncio.sleep(1e6)
def main() -> int:
    print("MAIN")
    return run(commands, background=[ticker])
"""
)
Path("src/main.ts").write_text(
    """import * as api from "./client/apiClient";
const marker = "A";
setInterval(() => api.greet({ name: marker }).then((t) => (document.body.textContent = t)), 300);
"""
)
config = CONFIG.read_text().split("\n[plugins")[0].rstrip() + "\n"
CONFIG.write_text(re.sub(r"\b(1420|5190)\b", str(PORT), config))

# those of a previous session
pyproject = Path("pyproject.toml").read_text()
if added := [name for name in ("humanize", "numpy") if f'"{name}' in pyproject]:
    env = {k: v for k, v in os.environ.items() if k != "UV_NO_SYNC"}
    subprocess.run(["uv", "remove", "-q", *added], check=True, env=env)

# another project uses the port
other = socket.socket()
other.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
other.bind(("127.0.0.1", PORT))
other.listen()

command = ["uv", "run", "--with-editable", os.environ["CLI"], "pytauri-next"]
dev = subprocess.Popen(
    [*command, *([PHONE] if PHONE else []), "dev", *sys.argv[2:]],
    stdin=subprocess.PIPE,
    stdout=subprocess.PIPE,
    stderr=subprocess.STDOUT,
    text=True,
    encoding="utf-8",
    errors="replace",
    env={**os.environ, "UV_NO_SYNC": "1"},
)
log: list[str] = []
failed: list[str] = []


def read() -> None:
    """Keep what `dev` and the app print."""
    assert dev.stdout is not None
    for line in dev.stdout:
        log.append(re.sub(r"\x1b\[[0-9;]*m", "", line.rstrip()))  # noqa: PERF401


threading.Thread(target=read, daemon=True).start()


def expect(what: str, *patterns: str, since: int, timeout: float = 45) -> None:
    """The lines `patterns`, in this order, after the line `since` of the log."""
    start, at = time.monotonic(), since
    for pattern in patterns:
        while True:
            found = next(
                (i for i in range(at, len(log)) if re.search(pattern, log[i])), None
            )
            if found is not None:
                at = (
                    found  # the next one may be on this line: two outputs, one terminal
                )
                break
            if time.monotonic() - start > timeout or dev.poll() is not None:
                print(f"FAILED {what}: no /{pattern}/", flush=True)
                print("\n".join(f"     | {line[:180]}" for line in log[since:][-20:]))
                failed.append(what)
                return
            time.sleep(0.05)
    print(f"ok     {what} ({time.monotonic() - start:.1f} s)", flush=True)
    time.sleep(1.2)


def edit(path: Path, old: str, new: str) -> int:
    """Replace `old`; returns where the log is."""
    text = path.read_text()
    assert old in text, (path, old)
    at = len(log)
    path.write_text(text.replace(old, new, 1))
    return at


def key(name: str) -> int:
    """Press a key."""
    assert dev.stdin is not None
    at = len(log)
    dev.stdin.write(name + "\n")
    dev.stdin.flush()
    return at


def add(*packages: str) -> int:
    """`uv add`."""
    at = len(log)
    env = {k: v for k, v in os.environ.items() if k != "UV_NO_SYNC"}
    subprocess.run(["uv", "add", "-q", *packages], check=True, env=env)
    return at


expect(
    "start, on another port",
    f"port {PORT} is used by another program",
    "CALL one A",
    since=0,
    timeout=900,
)
at = edit(SERVICES, "one {name}", "two {name}")
expect("a change reaches the module that imports it", "CALL two A kept", since=at)
at = edit(SERVICES, "    name: str\n", '    name: str\n    title: str = "Dr"\n')
edit(INIT, "greeting(body.name)", "greeting(body.title + body.name)")
expect("a new field in a model", "CALL two DrA", since=at)
at = edit(SERVICES, 'return f"two', 'return f"two" (')
expect("a syntax error is said", r"services\.py:\d+: .*goes on", since=at)
at = edit(SERVICES, 'return f"two" (', 'return f"three')
expect("then fixed", "CALL three", since=at)
at = edit(SERVICES, "def greeting", "1 / 0\ndef greeting")
expect("an error: the app goes on", "ZeroDivisionError", "still running", since=at)
edit(SERVICES, "1 / 0\ndef", "def")
time.sleep(1.2)
at = edit(INIT, "TICK one", "TICK two")
# two outputs, the app's and the tool's: in any order
expect("a background task restarts", "TICK two", since=at)
expect("and the tool says it", "restarted .* ticker", since=at)
at = edit(Path("src/main.ts"), '"A"', '"B"')
expect("the page", "CALL three DrB", since=at)
at = edit(INIT, '"MAIN"', '"MAIN2"')
expect("main() needs a restart", "`main` already ran", since=at)
expect("r", "restarting", "MAIN2", "CALL three", since=key("r"))
at = add("humanize")
done = "on the device: humanize" if PHONE else "restarting: "
expect("uv add", done, "CALL three", since=at, timeout=90)
at = edit(SERVICES, "state =", "import humanize\nstate =")
edit(SERVICES, "three {name}", "four {humanize.intcomma(12345)}")
expect("the new package", "CALL four 12,345", since=at)
at = add("numpy")
done = "on the device: .*numpy" if PHONE else "restarting: "
expect("uv add, native", done, "CALL four", since=at, timeout=180)
at = edit(SERVICES, "import humanize\n", "import humanize\nimport numpy as np\n")
edit(SERVICES, "four {", "five {np.arange(4).sum()} {")
expect("the native package", "CALL five 6 12,345", since=at)
at = edit(INIT, "from app.services", "import app.missing\nfrom app.services")
key("r")
expect("a crash at the start", "No module named 'app.missing'", "crashed", since=at)
at = edit(INIT, "import app.missing\n", "")
expect("saving starts the app again", "restarting", "CALL five", since=at)
good = CONFIG.read_text()
at = edit(CONFIG, "[build]", "[build")
expect("app.toml with an error", r"app\.toml.*goes on", since=at)
at = len(log)
CONFIG.write_text(good + "\n[plugins.device]\n")
expect("a plugin", "restarting: .*app.toml", "CALL five", since=at, timeout=600)
at = edit(
    INIT, "from app.services", "from pytauri_wheel import device\nfrom app.services"
)
edit(INIT, 'print("TICK two")', 'print("TICK", await device.info())')
expect("the plugin", r"DeviceInfo\(model=", since=at)
(APP / "data.txt").write_text("v1")
where = '(__import__("pathlib").Path(__file__).parent / "data.txt").read_text()'
at = edit(SERVICES, "five {", f"six {{{where}}} {{")
expect("a data file", "CALL six v1", since=at)
at = len(log)
(APP / "data.txt").write_text("v2")
expect("a data file that changes", "CALL six v2", since=at)

key("q")
print("ok     q" if dev.wait(30) == 0 else "FAILED q")
time.sleep(2)
with socket.socket() as s:
    if s.connect_ex(("127.0.0.1", PORT + 1)) == 0:
        failed.append("the dev server is left behind")
print("FAILED: " + ", ".join(failed) if failed else "dev session: OK")
sys.exit(bool(failed))
