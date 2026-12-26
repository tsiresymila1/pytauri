"""Give a server of this computer to the phones of the local network. Not a public API.

The firewall of macOS lets the programs of known developers accept connections, and stops the
others until the user allows them: the official Node is signed by its foundation, the Python
of uv and of Homebrew by nobody. So on macOS, it is Node that listens, when there is one.
"""

from __future__ import annotations

import shutil
import socket
import subprocess
import sys
import threading
from contextlib import suppress
from functools import lru_cache
from urllib.parse import urlsplit

_RELAY = """
const net = require("net");
const [port, host, target] = process.argv.slice(1);
const server = net.createServer({ allowHalfOpen: true }, (phone) => {
  const local = net.connect({ host, port: +target, allowHalfOpen: true });
  phone.on("error", () => local.destroy()).on("close", () => local.destroy());
  local.on("error", () => phone.destroy());
  phone.pipe(local).pipe(phone);
});
server.on("error", () => process.exit(1));
server.listen(+port, "0.0.0.0", () => console.log(server.address().port));
process.stdin.on("end", () => process.exit()).resume(); // this command is over, even killed
"""

_relays: list[subprocess.Popen[str]] = []  # their standard input stays open


def lan_address() -> str:
    """The address of this computer on the local network."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
        probe.connect(("192.0.2.1", 9))  # nothing is sent: which network is used
        return str(probe.getsockname()[0])


def _output(*command: str) -> str:
    with suppress(OSError, subprocess.TimeoutExpired):
        result = subprocess.run(
            command,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            timeout=15,
            check=False,
        )
        return result.stdout.strip() if result.returncode == 0 else ""
    return ""


@lru_cache(maxsize=1)
def trusted_node() -> str | None:
    """The Node that the firewall of macOS lets through; `None` elsewhere."""
    node = shutil.which("node") if sys.platform == "darwin" else None
    if node is None:
        return None
    # behind the scripts of the version managers
    path = _output(node, "-p", "process.execPath")
    signed = "Authority=Developer ID Application" in _output(
        "codesign", "-d", "--verbose=2", path
    )
    return path if signed else None


def share(host: str, port: int, public: int = 0) -> int:
    """Give the server `host:port` to the local network, as long as this process runs.

    `public`: the port wanted. Returns the one that phones use, another if it is taken.
    """
    if node := trusted_node():
        for wanted in dict.fromkeys((public, 0)):
            relay = subprocess.Popen(
                [node, "-e", _RELAY, str(wanted), host, str(port)],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                text=True,
                start_new_session=True,  # Ctrl+C is for us: the phones are told the end
            )
            assert relay.stdout is not None
            if line := relay.stdout.readline().strip():
                _relays.append(relay)
                return int(line)
            relay.wait()
    try:
        server = socket.create_server(("", public))
    except OSError:
        server = socket.create_server(("", 0))
    threading.Thread(target=_relay, args=(server, host, port), daemon=True).start()
    return int(server.getsockname()[1])


def _relay(server: socket.socket, host: str, port: int) -> None:
    def copy(source: socket.socket, target: socket.socket) -> None:
        with suppress(OSError):
            while data := source.recv(65536):
                target.sendall(data)
        with suppress(OSError):
            target.shutdown(socket.SHUT_WR)

    while True:
        client, _ = server.accept()
        try:
            upstream = socket.create_connection((host, port))
        except OSError:
            client.close()
            continue
        for pair in ((client, upstream), (upstream, client)):
            threading.Thread(target=copy, args=pair, daemon=True).start()


def share_url(url: str, address: str | None = None) -> str:
    """Like `share`, for the server at `url`; returns its address for a phone."""
    parts = urlsplit(url)
    port = share(parts.hostname or "localhost", parts.port or 80)
    return f"{parts.scheme}://{address or lan_address()}:{port}{parts.path}"
