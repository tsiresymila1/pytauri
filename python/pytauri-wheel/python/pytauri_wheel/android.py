"""Android features written in Kotlin, called from Python.

A Python package with an `android/` directory holding a `plugin.toml` and Kotlin files is an
Android plugin (`pytauri-next plugin new NAME --android` creates one):
`pytauri-next android build` compiles the Kotlin into the app.

```python
from pytauri_wheel.android import AndroidPlugin

sensors = AndroidPlugin("sensors")


@commands.command()
async def battery() -> int:
    return (await sensors.call("battery"))["level"]
```
"""

import json
import sys
from collections.abc import Callable, Mapping
from typing import Any, Optional

import anyio.to_thread

__all__ = ["IS_ANDROID", "AndroidPlugin", "AndroidPluginError"]

IS_ANDROID = hasattr(sys, "getandroidapilevel")
"""Whether the app runs on Android: the plugins only exist there."""


class AndroidPluginError(RuntimeError):
    """The Kotlin side rejected a call, or there is no such plugin."""


class AndroidPlugin:
    """The Kotlin plugin `name`, as declared in its `plugin.toml`."""

    def __init__(self, name: str) -> None:
        """Nothing is loaded here: safe on every platform."""
        self.name = name

    def call_sync(
        self,
        command: str,
        args: Optional[Mapping[str, Any]] = None,
        *,
        on_event: Optional[Callable[[Any], None]] = None,
    ) -> Any:
        """Run the Kotlin method `command` (`@Command`) and wait for its answer.

        `args` fills the class given to `invoke.parseArgs`. `on_event` is called, from
        another thread, with each object sent to the `channel` of these arguments
        (`lateinit var channel: Channel`): sensors, progress... Not from `setup`: the
        app must be started. In a coroutine, use [call][pytauri_wheel.android.AndroidPlugin.call].
        """
        if not IS_ANDROID:
            raise AndroidPluginError(
                f"the plugin `{self.name}` only exists on Android (see `IS_ANDROID`)"
            )
        from pytauri import EXT_MOD  # noqa: PLC0415

        def receive(event: str) -> None:
            assert on_event is not None
            on_event(json.loads(event))

        try:
            answer: str = EXT_MOD.android_call(
                self.name,
                command,
                json.dumps(dict(args or {})),
                None if on_event is None else receive,
            )
        except RuntimeError as e:
            raise AndroidPluginError(f"{self.name}.{command}: {e}") from None
        return json.loads(answer)

    async def call(
        self,
        command: str,
        args: Optional[Mapping[str, Any]] = None,
        *,
        on_event: Optional[Callable[[Any], None]] = None,
    ) -> Any:
        """Like [call_sync][pytauri_wheel.android.AndroidPlugin.call_sync], in a coroutine."""
        return await anyio.to_thread.run_sync(
            lambda: self.call_sync(command, args, on_event=on_event)
        )

    async def request_permission(self, alias: str) -> bool:
        """Ask the user for the permission `alias` (`@Permission` of the Kotlin class).

        Android shows its dialog the first times only; returns whether it is granted.
        """
        state = await self.call("requestPermissions", {"permissions": [alias]})
        return bool(state.get(alias) == "granted")
