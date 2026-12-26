"""`pytauri-next go`: the app on a phone that has PyTauri Go, without SDK or cable.

PyTauri Go (`examples/pytauri-go`) scans the QR code printed here, which is the address of a
small HTTP server, and gets from it what `android dev` sends with `adb`: the runner, the code
of the app and the packages that are not in PyTauri Go. Then it asks for the changes.

All the routes are `POST /<token>/<route>`:

- `open`: the phone says what it has (`machine`, `packages`, `site`); answers a tar archive
  with `session.json`, `dev/` and, unless the phone has this one already, `dev-site/`
- `events`: those after the number `since`; waits for one
- `log`: what the app printed
- `exit`: the code of Python is over

The token keeps the other devices of the network out. Nothing is encrypted, no more than the
page, that the dev server gives over HTTP: for a network that you trust.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import re
import secrets
import subprocess
import sys
import tempfile
import threading
import time
from collections.abc import Callable
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, cast
from urllib.parse import urlsplit
from urllib.request import urlopen

from pytauri_next_cli import _android_python, _lan, android

SCHEME = "pytauri-go"
PACKAGE = "com.pytauri.go"
"""Of PyTauri Go."""
_ALPHABET = "abcdefghjkmnpqrstuvwxyz23456789"  # can be typed: no 0/o, 1/l/i
_INDEX_URLS = ["https://pypi.flet.dev"]
"""Without `index-urls` in the project: it may never have been built for Android."""
_WAIT = 25.0
"""Seconds before an empty answer to `events`: less than the timeouts of routers."""
_MAX_BODY = 1 << 20


class _Session:
    """Stands for the process that prints the logs, for `_phone_dev`: until the end."""

    pid = 0
    returncode: int | None = None

    def poll(self) -> int | None:
        return self.returncode


class GoPhone:
    """What `_phone_dev` needs of the phones with PyTauri Go: any number of them."""

    name = "go"
    artifact = "packages"
    suffix = ".kt"
    back = "open the app again"
    package = "the server"

    def __init__(
        self,
        root: Path,
        app_dir: Path,
        *,
        wheels: list[Path],
        log: Callable[[str], None],
        host: str | None = None,
        device: android.Device | None = None,
    ) -> None:
        """`host`: the address of this computer, when the one found is of another network.

        `device`: a phone on a cable, that needs no network.
        """
        self.root = root
        self.app_dir = app_dir
        self.wheels = wheels
        self.device = device
        self.host = "127.0.0.1" if device else host or _lan.lan_address()
        self.port = 0
        """The one that the phones use: `_lan.share` listens to it."""
        self.label = device.serial if device else self.host
        self._ports: list[int] = []
        self._ended = threading.Event()
        self.log = log
        self._on_exit: Callable[[int], None] = lambda _code: None
        self._session = _Session()
        self._server: ThreadingHTTPServer | None = None
        self._package_dir = root
        self._env: dict[str, str] = {}
        self._building = threading.Lock()
        self._changed = threading.Condition()
        self._events: list[Any] = []
        # a phone that comes back asks for what is after a number of an older server
        self._first = time.time_ns() // 1_000_000
        self.token = ""

    # --- for `_phone_dev`

    def ensure(self, *, rebuild: bool) -> None:
        """Nothing to build; `rebuild`: install the packages again."""
        if rebuild:
            for stamp in (self.root / "target" / "go").glob("*.ok"):
                stamp.unlink()
        if any(self.app_dir.rglob("*.kt")):
            self.log(
                "warning: the app has Kotlin code, that PyTauri Go does not: use `android dev`"
            )

    def url(self, dev_url: str) -> str:
        """The dev server, seen from the phone."""
        if self.device is None:
            return _lan.share_url(dev_url, self.host)
        self._ports.append(urlsplit(dev_url).port or 80)
        return dev_url

    def start(
        self,
        package_dir: Path,
        env: dict[str, str],
        _logs: subprocess.Popen[Any] | None,
        on_exit: Callable[[int], None],
    ) -> subprocess.Popen[Any]:
        """Wait for the phones, or have them start the app again."""
        self._package_dir, self._env, self._on_exit = package_dir, env, on_exit
        if self._server is None:
            self.serve()
            self._show()
        else:
            self._send({"restart": True})
        return cast("subprocess.Popen[Any]", self._session)

    def follow(
        self, logs: subprocess.Popen[Any], _on_exit: Callable[[int], None]
    ) -> subprocess.Popen[Any]:
        """Never needed: the session lasts as long as the command."""
        return logs

    def running(self, _logs: subprocess.Popen[Any] | None) -> bool:
        """The changes are sent in any case: a phone may come back."""
        return True

    def connected(self) -> bool:
        """The server is here, with or without a phone."""
        return True

    def push(self, package_dir: Path, paths: list[Path]) -> None:
        """Send the changed files, for the app to reload them."""

        def name(path: Path) -> str:
            return path.relative_to(package_dir.parent).as_posix()

        files = {name(p): p.read_bytes() for p in paths if p.is_file()}
        self._send(
            {
                "files": {n: base64.b64encode(c).decode() for n, c in files.items()},
                "gone": [name(p) for p in paths if not p.exists()],
                "message": [n for n in files if n.endswith(".py")] or None,
            }
        )

    def message(self, error: Any) -> None:
        """Show an error on the screen of the app."""
        self._send({"files": {}, "gone": [], "message": error})

    def end(self) -> None:
        """The phones go back to the home page of PyTauri Go."""
        self._send({"end": True})
        time.sleep(0.5)  # the answers being written
        self._session.returncode = 0
        self._ended.set()
        if self.device is not None:
            for port in self._ports:
                self.device.run("reverse", "--remove", f"tcp:{port}", check=False)
        if self._server is not None:
            self._server.shutdown()
            self._server.server_close()

    # --- the server

    def serve(self) -> None:
        """Listen, with the same address as last time if it is free: phones remember it."""
        saved = self.root / "target" / "go" / "address.json"
        try:
            port, self.token = json.loads(saved.read_text("utf-8"))
        except (OSError, ValueError):
            port = 0
            self.token = "".join(secrets.choice(_ALPHABET) for _ in range(8))
        handler = type("Handler", (_Handler,), {"go": self})
        server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        server.daemon_threads = True
        self._server = server
        if self.device is None:
            self.port = _lan.share("127.0.0.1", server.server_port, port)
        else:
            self.port = server.server_port
            self._ports.append(self.port)
        # a port of the cable is of no use to the phones of the network
        saved.parent.mkdir(parents=True, exist_ok=True)
        kept = self.port if self.device is None else port
        saved.write_text(json.dumps([kept, self.token]), "utf-8")
        saved.chmod(0o600)
        threading.Thread(target=server.serve_forever, daemon=True).start()

    @property
    def address(self) -> str:
        """What the QR code says."""
        return f"{SCHEME}://{self.host}:{self.port}/{self.token}"

    def _open_on_device(self, device: android.Device) -> None:
        """Forward the ports of the phone here, then open PyTauri Go with the address."""

        def forward(*, check: bool) -> None:
            for port in self._ports:
                device.run("reverse", f"tcp:{port}", f"tcp:{port}", check=check)

        def keep() -> None:  # a phone forgets them when it is unplugged
            while not self._ended.wait(3):
                forward(check=False)

        if not device.installed_at():
            raise android.AndroidError(
                f"PyTauri Go is not installed on {device.serial}"
            )
        forward(check=True)
        threading.Thread(target=keep, daemon=True).start()
        view = ("am", "start", "-a", "android.intent.action.VIEW", "-d", self.address)
        device.stop()  # it only reads the address when it starts
        device.run("shell", *view, device.package)
        self.log(f"PyTauri Go is open on {device.serial}: press Connect there")

    def _show(self) -> None:
        if self.device is not None:
            return self._open_on_device(self.device)
        import segno  # noqa: PLC0415

        print(file=sys.stderr)
        segno.make(self.address, error="m").terminal(  # pyright: ignore[reportUnknownMemberType]
            out=sys.stderr, compact=sys.platform != "win32"
        )
        self.log("scan it with PyTauri Go, on the same Wi-Fi as this computer")
        self.log(f"or type the address there: {self.address.partition('://')[2]}")
        threading.Thread(target=self._check_firewall, daemon=True).start()

    def _check_firewall(self) -> None:
        """A firewall also stops what this computer sends to its own address."""
        if self.host != _lan.lan_address():
            return
        url = f"http://{self.host}:{self.port}/{self.token}/log"
        try:
            with urlopen(url, b'{"lines": []}', timeout=3):
                return
        except OSError:
            self.log(
                "warning: the firewall of this computer stops the phones. Allow Python to "
                "accept incoming connections"
                + (
                    ": System Settings > Network > Firewall > Options"
                    if sys.platform == "darwin"
                    else f" (port {self.port})"
                )
            )

    def _send(self, event: Any) -> None:
        with self._changed:
            self._events.append(event)
            self._changed.notify_all()

    def events(self, since: int, wait: float = _WAIT) -> dict[str, Any]:
        """Those after the number `since`, as soon as there is one."""
        with self._changed:
            start = since - self._first
            if not 0 <= start <= len(self._events):  # of a previous `go`
                return {"seq": self._seq(), "events": [{"restart": True}]}
            self._changed.wait_for(lambda: len(self._events) > start, wait)
            return {"seq": self._seq(), "events": self._events[start:]}

    def _seq(self) -> int:
        return self._first + len(self._events)

    def open(self, phone: dict[str, Any]) -> bytes:
        """The archive of the app, for this phone."""
        with self._changed:
            seq = (
                self._seq()
            )  # before reading the files: a change is sent twice, not lost
        self.log(f"{phone.get('model') or 'a phone'} opens the app")
        packages = [str(p) for p in phone.get("packages", [])]
        key, site = self.site(str(phone.get("machine")), packages)
        config = android.app_config(self.app_dir)
        options = _android_python.settings(self.root)
        session = {
            "seq": seq,
            "site": key,
            "name": str(config.get("productName", self.root.name)),
            "color": android.bars_color(config),
            "edge_to_edge": options.edge_to_edge,
            "fullscreen": options.fullscreen,
            "orientation": options.orientation,
        }
        files = {"session.json": json.dumps(session).encode()}
        for name, content in android.dev_files(self._package_dir, self._env).items():
            files[f"dev/{name}"] = content
        if phone.get("site") != key:
            for path in site.rglob("*"):
                if path.is_file():
                    name = path.relative_to(site).as_posix()
                    files[f"dev-site/{name}"] = path.read_bytes()
        return android.tar(files)

    def site(self, machine: str, packages: list[str]) -> tuple[str, Path]:
        """The packages of the app that PyTauri Go does not have, and their fingerprint.

        `packages`: those it has, `name-version`.
        """
        abi = android.ABIS.get(machine)
        if abi is None:
            raise android.AndroidError(f"this phone is not supported ({machine})")
        for package in packages:  # they become names of directories, and requirements
            if not re.fullmatch(r"\w[\w.]*-\w[\w.+!]*", package):
                raise android.AndroidError(f"not a package: {package!r}")
        # the native side of these two is in PyTauri Go: another version cannot be added
        ours = {"pytauri_next", "pytauri_next_wheel"}
        pins = [p.replace("-", "==") for p in packages if p.partition("-")[0] in ours]
        requirements = _android_python.dependencies(self.root)
        index_urls = _android_python.settings(self.root).index_urls or _INDEX_URLS
        used = [machine, sorted(packages), requirements, index_urls]
        key = hashlib.sha256(json.dumps(used).encode()).hexdigest()[:16]
        out = self.root / "target" / "go" / key
        stamp = out.with_name(f"{key}.ok")
        with self._building:
            if stamp.is_file():
                return key, out
            self.log("installing the packages that PyTauri Go does not have")
            with tempfile.TemporaryDirectory() as temporary:
                installed = Path(temporary)
                for package in packages:
                    (installed / f"{package}.dist-info").mkdir()
                try:
                    added = _android_python.new_packages(
                        [*requirements, *pins],
                        installed,
                        out,
                        abi,
                        env=dict(os.environ),
                        index_urls=index_urls,
                        wheels=[*self.wheels, android.CACHE / "wheels"],
                        pytauri_src=None,
                    )
                except android.AndroidError as e:
                    if "not exist" in str(e):
                        raise
                    raise android.AndroidError(
                        f"{e}\nThe details are in the terminal. PyTauri Go has "
                        f"{', '.join(pins) or 'no pytauri'}: is it up to date?"
                    ) from e
            if added is None:
                raise android.AndroidError(
                    "a dependency of the app has Kotlin code, that PyTauri Go does not: "
                    "use `android dev`"
                )
            out.mkdir(parents=True, exist_ok=True)
            stamp.touch()
            self.log("sent with the app: " + (", ".join(added) or "nothing more"))
        return key, out

    def answer(self, route: str, body: dict[str, Any]) -> bytes | None:
        """The answer to a phone; `None`: no such route."""
        if route == "open":
            return self.open(body)
        if route == "events":
            return json.dumps(self.events(int(body["since"]))).encode()
        if route == "log":
            for line in body["lines"]:
                # a terminal obeys to its control characters: only the colors
                text = re.sub(r"\x1b(?!\[[\d;]*m)|[\x00-\x08\x0b-\x1a\x7f]", "", line)
                print(text, file=sys.stderr, flush=True)
            return b"{}"
        if route == "exit":
            self._on_exit(int(body["code"]))
            return b"{}"
        return None


class _Handler(BaseHTTPRequestHandler):
    """HTTP for `GoPhone.answer`."""

    go: GoPhone
    protocol_version = "HTTP/1.1"
    timeout = 60

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        """Not in the logs of the app."""

    def do_POST(self) -> None:
        token, _, route = self.path.lstrip("/").partition("/")
        size = int(self.headers.get("Content-Length") or 0)
        allowed = hmac.compare_digest(token.encode(), self.go.token.encode())
        if not allowed or not 0 <= size <= _MAX_BODY:
            self.close_connection = True  # the body is not read
            return self._reply(404, b"not here")
        try:
            answer = self.go.answer(route, json.loads(self.rfile.read(size) or b"{}"))
        except android.AndroidError as e:
            self.go.log(f"error: {e}")
            return self._reply(500, str(e).encode())
        except (ValueError, KeyError, TypeError) as e:
            return self._reply(400, repr(e).encode())
        return (
            self._reply(404, b"not here")
            if answer is None
            else self._reply(200, answer)
        )

    def _reply(self, status: int, body: bytes) -> None:
        try:
            self.send_response(status)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        except OSError:  # the phone is gone
            self.close_connection = True
