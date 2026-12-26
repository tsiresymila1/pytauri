"""The page of PyTauri Go: scan a code, or open an app again."""

import asyncio
import platform
from importlib.metadata import version

from pydantic import BaseModel
from pytauri_wheel import Commands, InvokeException, run
from pytauri_wheel.mobile import IS_ANDROID, MobilePlugin, MobilePluginError

from pytauri_go import client

commands = Commands()  # next to app.toml
_native = MobilePlugin("pytauri-go")


class App(BaseModel):
    """An app opened before."""

    name: str
    address: str


class Home(BaseModel):
    """What the page shows."""

    recent: list[App]
    link: str | None
    """The address of the link that opened PyTauri Go: the user confirms it."""
    versions: str
    """What an app gets here."""


@commands.command()
async def home() -> Home:
    """The apps opened before, and the link that was followed."""
    link = await _native.call("link") if IS_ANDROID else None
    try:
        link = client.parse(link) if link else None
    except client.GoError:
        link = None
    versions = (
        f"PyTauri Go {version('pytauri-go')} · "
        f"pytauri-next-wheel {version('pytauri-next-wheel')} · "
        f"Python {platform.python_version()}"
    )
    recent = [App(**r) for r in client.recent()]
    return Home(recent=recent, link=link, versions=versions)


@commands.command()
async def clear_recent() -> None:
    """Forget the apps opened before."""
    client.RECENT.unlink(missing_ok=True)


@commands.command()
async def scan() -> str | None:
    """The address in the QR code; nothing if the user gave up."""
    try:
        text = await _native.call("scan")
        return client.parse(text) if text else None
    except (MobilePluginError, client.GoError) as e:
        raise InvokeException(str(e).removeprefix("pytauri-go.scan: ")) from e


@commands.command()
async def open_app(body: str) -> None:
    """Get the app at this address, then start again with it."""
    try:
        address = client.parse(body)
        model = ""
        if IS_ANDROID:
            model = await _native.call("model")
            cable = address.startswith("127.0.0.1:")
            if not cable and not await _native.call("allowNetwork"):
                raise InvokeException(
                    "Android keeps PyTauri Go off the Wi-Fi. Allow `Nearby devices` in "
                    "Settings > Apps > PyTauri Go > Permissions."
                )
        await asyncio.to_thread(client.open_app, address, model)
    except client.GoError as e:
        raise InvokeException(str(e)) from e
    if IS_ANDROID:
        await _native.call("restart")


def main() -> int:
    """Run the home page."""
    return run(commands)
