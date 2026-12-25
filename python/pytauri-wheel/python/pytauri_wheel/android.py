"""Android features written in Kotlin, called from Python.

A Python package with an `android/` directory holding a `plugin.toml` and Kotlin files is an
Android plugin (`pytauri-next plugin new NAME --android` creates one):
`pytauri-next android build` compiles the Kotlin into the app.

```python
from pytauri_wheel.android import AndroidPlugin

sensors = AndroidPlugin("sensors")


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

__all__ = ["IS_ANDROID", "AndroidPlugin", "AndroidPluginError"]

IS_ANDROID = hasattr(sys, "getandroidapilevel")
"""Whether the app runs on Android: the plugins only exist there."""


class AndroidPluginError(RuntimeError):
    """The Kotlin side raised an exception, or there is no such plugin."""


class AndroidPlugin:
    """The Kotlin plugin `name`, as declared in its `plugin.toml`."""

    def __init__(self, name: str) -> None:
        """Nothing is loaded here: safe on every platform."""
        self.name = name

    def _call(
        self, command: str, args: Optional[Mapping[str, Any]], events: int
    ) -> Any:
        if not IS_ANDROID:
            raise AndroidPluginError(
                f"the plugin `{self.name}` only exists on Android (see `IS_ANDROID`)"
            )
        from pytauri import EXT_MOD  # noqa: PLC0415

        try:
            answer = json.loads(
                EXT_MOD.android_call(
                    self.name, command, json.dumps(dict(args or {})), events
                )
            )
        except RuntimeError as e:
            if self.name.startswith("pytauri-") and "no Android plugin" in str(e):
                table = f"[plugins.{self.name.removeprefix('pytauri-')}]"
                raise AndroidPluginError(f"add {table} to app.toml") from None
            raise AndroidPluginError(f"{self.name}.{command}: {e}") from None
        if "error" in answer:
            raise AndroidPluginError(f"{self.name}.{command}: {answer['error']}")
        return answer["ok"]

    def call_sync(self, command: str, args: Optional[Mapping[str, Any]] = None) -> Any:
        """Run the Kotlin method `command` (`@Command`) and wait for its answer.

        `args` are read with `call.string("name")`, `call.int("name")`... In a coroutine,
        use [call][pytauri_wheel.android.AndroidPlugin.call].
        """
        return self._call(command, args, 0)

    async def call(self, command: str, args: Optional[Mapping[str, Any]] = None) -> Any:
        """Like [call_sync][pytauri_wheel.android.AndroidPlugin.call_sync], in a coroutine."""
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

        Returns the function that stops it (`call.onClose { }` in Kotlin).
        """
        if not IS_ANDROID:
            self._call(command, args, 0)  # raises
        from pytauri import EXT_MOD  # noqa: PLC0415

        events: int = EXT_MOD.android_listen(lambda event: on_event(json.loads(event)))
        try:
            self._call(command, args, events)
        except BaseException:
            EXT_MOD.android_close(events)
            raise
        return lambda: EXT_MOD.android_close(events)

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

    async def request_permission(self, *names: str) -> bool:
        """Ask the user for permissions (`android.permission.CAMERA`), if needed.

        `plugin.toml` lists them too. Android shows its dialog the first times only;
        returns whether they are granted.
        """
        return bool(await self.call("requestPermission", {"names": list(names)}))
