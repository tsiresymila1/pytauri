"""What a phone does, written in Kotlin (Android) or Swift (iOS), called from Python.

A Python package with a directory `android/` and a directory `ios/`, or one of them, each with
a `plugin.toml` and its sources, is a plugin (`pytauri-next plugin new NAME --mobile` creates
one): `pytauri-next android build` and `pytauri-next ios build` compile it into the app.

```python
from pytauri_wheel.mobile import MobilePlugin

sensors = MobilePlugin("sensors")


@commands.command()
async def battery() -> int:
    return await sensors.call("battery")


async with sensors.stream("gyroscope") as events:
    async for event in events:
        print(event["x"])
```

The usual ones are ready: [pytauri_wheel.notifications][], [pytauri_wheel.background][],
[pytauri_wheel.device][].
"""

import asyncio
import json
import sys
from collections.abc import AsyncIterator, Callable, Mapping
from contextlib import asynccontextmanager
from typing import Any, Optional

import anyio
import anyio.to_thread

__all__ = [
    "IS_ANDROID",
    "IS_IOS",
    "IS_MOBILE",
    "MobilePlugin",
    "MobilePluginError",
]

IS_ANDROID = hasattr(sys, "getandroidapilevel")
"""Whether the app runs on Android."""
IS_IOS = sys.platform == "ios"
"""Whether the app runs on an iPhone or an iPad."""
IS_MOBILE = IS_ANDROID or IS_IOS
"""Whether the app runs on a phone or a tablet: the plugins only exist there."""


class MobilePluginError(RuntimeError):
    """The Kotlin or Swift side raised an error, or there is no such plugin."""


class MobilePlugin:
    """The plugin `name`, as declared in its `plugin.toml`."""

    def __init__(self, name: str) -> None:
        """Nothing is loaded here: safe on every platform."""
        self.name = name

    def _call(
        self, command: str, args: Optional[Mapping[str, Any]], events: int
    ) -> Any:
        if not IS_MOBILE:
            raise MobilePluginError(
                f"the plugin `{self.name}` only exists on a phone (see `IS_MOBILE`)"
            )
        from pytauri import EXT_MOD  # noqa: PLC0415

        call = EXT_MOD.ios_call if IS_IOS else EXT_MOD.android_call
        try:
            answer = json.loads(
                call(self.name, command, json.dumps(dict(args or {})), events)
            )
        except RuntimeError as e:
            answer = {"error": str(e)}
        if (error := answer.get("error")) is not None:
            missing = f"no {'iOS' if IS_IOS else 'Android'} plugin"
            if self.name.startswith("pytauri-") and missing in error:
                table = f"[plugins.{self.name.removeprefix('pytauri-')}]"
                raise MobilePluginError(f"add {table} to app.toml")
            raise MobilePluginError(f"{self.name}.{command}: {error}")
        return answer["ok"]

    def call_sync(self, command: str, args: Optional[Mapping[str, Any]] = None) -> Any:
        """Run `command` and wait for its answer.

        A method with `@Command` in Kotlin, or `command("name") { call in ... }` in Swift.
        `args` are read with `call.string("name")`, `call.int("name")`... In a coroutine,
        use [call][pytauri_wheel.mobile.MobilePlugin.call].
        """
        return self._call(command, args, 0)

    async def call(self, command: str, args: Optional[Mapping[str, Any]] = None) -> Any:
        """Like [call_sync][pytauri_wheel.mobile.MobilePlugin.call_sync], in a coroutine."""
        # abandoned: a dialog that the user leaves open must not keep a cancelled task
        return await anyio.to_thread.run_sync(
            self._call, command, args, 0, abandon_on_cancel=True
        )

    def listen(
        self,
        command: str,
        on_event: Callable[[Any], None],
        args: Optional[Mapping[str, Any]] = None,
    ) -> Callable[[], None]:
        """Run `command`, then call `on_event`, from another thread, with what it sends.

        Returns the function that stops it (`call.onClose { }`).
        """
        if not IS_MOBILE:
            self._call(command, args, 0)  # raises
        from pytauri import EXT_MOD  # noqa: PLC0415

        listen = EXT_MOD.ios_listen if IS_IOS else EXT_MOD.android_listen
        close = EXT_MOD.ios_close if IS_IOS else EXT_MOD.android_close
        events: int = listen(lambda event: on_event(json.loads(event)))
        try:
            self._call(command, args, events)
        except BaseException:
            close(events)
            raise
        return lambda: close(events)

    @asynccontextmanager
    async def stream(
        self, command: str, args: Optional[Mapping[str, Any]] = None, *, size: int = 256
    ) -> AsyncIterator[AsyncIterator[Any]]:
        """The events of `command`, for `async for`, until the end of the `async with`.

        When they come faster than they are read, only the last `size` are kept.
        """
        send, receive = anyio.create_memory_object_stream[Any](size)
        loop = asyncio.get_running_loop()

        def push(event: Any) -> None:
            while True:
                try:
                    return send.send_nowait(event)
                except anyio.WouldBlock:
                    receive.receive_nowait()  # the oldest
                except (anyio.BrokenResourceError, anyio.ClosedResourceError):
                    return None

        def on_event(event: Any) -> None:
            try:
                loop.call_soon_threadsafe(push, event)
            except RuntimeError:
                pass  # the loop is closed: the app exits

        with send, receive:
            stop = await anyio.to_thread.run_sync(
                lambda: self.listen(command, on_event, args)
            )
            try:
                yield receive
            finally:
                with anyio.CancelScope(shield=True):
                    await anyio.to_thread.run_sync(stop)
