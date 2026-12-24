# ruff: noqa: D101, D103
"""IPC benchmark: what a frontend <-> Python round trip costs.

    uv run python benchmarks/ipc/bench.py [--json out.json]

The page (`frontend/index.html`) runs the measures and sends them to `report`, which
prints a table and closes the app.
"""

import json
import platform
import sys
from pathlib import Path

from pydantic import BaseModel, RootModel
from pytauri_wheel import AppHandle, Commands, JavaScriptChannelId, WebviewWindow, run

commands = Commands()


@commands.command()
async def ping() -> bytes:
    return b""


class Text(BaseModel):
    data: str


@commands.command()
async def echo_json(body: Text) -> Text:
    return body


@commands.command()
async def echo_bytes(body: bytes) -> bytes:
    return body


@commands.command()
async def echo_bytearray(body: bytes) -> bytearray:
    """Answer a `bytearray` (copied once into Tauri's buffer, no `bytes(...)` on the way)."""
    return bytearray(body)


@commands.command()
async def echo_bytearray_copy(body: bytes) -> bytes:
    """The same answer before: a `bytes` copy of the `bytearray`, then the bytes path."""
    return bytes(bytearray(body))


class Stream(BaseModel):
    channel: JavaScriptChannelId[RootModel[bytes]]
    count: int
    size: int


@commands.command()
async def stream(body: Stream, webview_window: WebviewWindow) -> None:
    """Send `count` binary messages of `size` bytes through a channel."""
    channel = body.channel.channel_on(webview_window.as_ref_webview())
    chunk = b"x" * body.size
    for _ in range(body.count):
        channel.send(chunk)


@commands.command()
async def progress(body: bytes) -> None:
    print("  ...", body.decode(), flush=True)


class Row(BaseModel):
    name: str
    value: float
    unit: str


Report = RootModel[list[Row]]


@commands.command()
async def report(body: Report, app_handle: AppHandle) -> None:
    rows = body.root
    print(
        f"IPC benchmark: {platform.system()} {platform.machine()}, Python {platform.python_version()}"
    )
    width = max(len(r.name) for r in rows)
    for r in rows:
        print(f"  {r.name:<{width}}  {r.value:>10.2f} {r.unit}")
    if "--json" in sys.argv:
        out = Path(sys.argv[sys.argv.index("--json") + 1])
        out.write_text(json.dumps([r.model_dump() for r in rows], indent=2))
    app_handle.exit(0)


if __name__ == "__main__":
    sys.exit(run(commands))
