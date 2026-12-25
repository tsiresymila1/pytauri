"""Work that goes on when the app is closed: services and periodic tasks.

```toml
# app.toml
[plugins.background]
```

```python
from pytauri_wheel import background


@background.service(title="Recording a track", text="Tap to open")
async def record(track: str) -> None:
    while True:
        await save_position(track)
        background.update(text="12 km")  # its notification
        await asyncio.sleep(5)


@background.every(hours=1, network=True)
async def sync() -> None: ...


await record.start(track="sunday")  # and `record.stop()`, `record.running()`
await sync.schedule()  # and `sync.cancel()`; once is enough, it survives a reboot
```

On Android they run in **another process**, with its own Python: Android may close the window
to free memory, and keep them. They share files and databases with the app, not its memory:
send it messages with `send()`, that it reads with `messages()`. A service shows a
notification as long as it runs. Android chooses when a periodic task runs, at most every
15 minutes, to save the battery.

On a computer they run in the app, as long as it is open.
"""

import asyncio
import json
import logging
import threading
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from datetime import timedelta
from importlib import import_module
from typing import Any, Optional

import anyio
import anyio.to_thread

from pytauri_wheel.android import IS_ANDROID, AndroidPlugin

__all__ = [
    "BackgroundService",
    "PeriodicTask",
    "every",
    "messages",
    "send",
    "service",
    "update",
]

_logger = logging.getLogger(__name__)
_android = AndroidPlugin("pytauri-background")
_Task = Callable[..., Awaitable[None]]
_worker = False
"""In the background process."""
_desktop: dict[str, "asyncio.Task[None]"] = {}
_listeners: set[Any] = set()


def _name(func: _Task) -> str:
    if "<locals>" in func.__qualname__:
        raise ValueError(f"{func.__qualname__}: a background task is a global function")
    if not asyncio.iscoroutinefunction(func):
        raise TypeError(f"{func.__qualname__}: a background task is an `async def`")
    return f"{func.__module__}:{func.__qualname__}"


def _start_desktop(name: str, run: Callable[[], Awaitable[None]]) -> None:
    async def task() -> None:
        try:
            await run()
        except Exception:
            _logger.exception("background task %s failed", name)

    if name not in _desktop or _desktop[name].done():
        _desktop[name] = asyncio.create_task(task())


async def _stop_desktop(name: str) -> None:
    task = _desktop.pop(name, None)
    if task is not None:
        task.cancel()
        await asyncio.wait([task])


class BackgroundService:
    """Made by [service][pytauri_wheel.background.service]."""

    def __init__(self, func: _Task, title: str, text: str) -> None:
        """See `service()`."""
        self.func = func
        self.name = _name(func)
        self.title = title
        self.text = text

    async def start(self, **kwargs: Any) -> None:
        """Start it with these arguments (JSON values); nothing if it runs already.

        From the open app: Android refuses to start a service from the background.
        """
        if not IS_ANDROID:
            _start_desktop(self.name, lambda: self.func(**kwargs))
            return
        # without the permission, the service runs, but its notification is hidden
        await _android.request_permission("android.permission.POST_NOTIFICATIONS")
        spec = {"name": self.name, "title": self.title, "text": self.text}
        await _android.call("start", {**spec, "args": json.dumps(kwargs)})

    async def stop(self) -> None:
        """Cancel it: `finally` blocks run."""
        if not IS_ANDROID:
            await _stop_desktop(self.name)
        else:
            await _android.call("stop", {"name": self.name})

    async def running(self) -> bool:
        """Whether it runs."""
        if not IS_ANDROID:
            return self.name in _desktop and not _desktop[self.name].done()
        return bool(await _android.call("running", {"name": self.name}))


def service(*, title: str, text: str = "") -> Callable[[_Task], BackgroundService]:
    """Declare a service; `title` and `text` are those of its notification."""
    return lambda func: BackgroundService(func, title, text)


class PeriodicTask:
    """Made by [every][pytauri_wheel.background.every]."""

    def __init__(
        self, func: _Task, interval: timedelta, network: bool, charging: bool
    ) -> None:
        """See `every()`."""
        self.func = func
        self.name = _name(func)
        self.interval = interval
        self.network = network
        self.charging = charging

    async def schedule(self) -> None:
        """Run it periodically from now on; nothing if it is scheduled already."""
        if IS_ANDROID:
            await _android.call(
                "schedule",
                {
                    "name": self.name,
                    "interval": int(self.interval.total_seconds() * 1000),
                    "network": self.network,
                    "charging": self.charging,
                },
            )
            return

        async def loop() -> None:
            while True:
                try:
                    await self.func()
                except Exception:
                    _logger.exception("background task %s failed", self.name)
                await asyncio.sleep(self.interval.total_seconds())

        _start_desktop(self.name, loop)

    async def cancel(self) -> None:
        """Stop running it."""
        if IS_ANDROID:
            await _android.call("unschedule", {"name": self.name})
        else:
            await _stop_desktop(self.name)


def every(
    *,
    days: float = 0,
    hours: float = 0,
    minutes: float = 0,
    network: bool = False,
    charging: bool = False,
) -> Callable[[_Task], PeriodicTask]:
    """Declare a periodic task, that can wait for the network, or for the charger."""
    interval = timedelta(days=days, hours=hours, minutes=minutes)
    if interval < timedelta(minutes=15):
        raise ValueError("Android runs periodic tasks at most every 15 minutes")
    return lambda func: PeriodicTask(func, interval, network, charging)


def update(
    *,
    title: Optional[str] = None,
    text: Optional[str] = None,
    progress: Optional[float] = None,
) -> None:
    """In a service: change its notification. `progress`, from 0 to 1, shows a bar."""
    if _worker:
        _android.call_sync(
            "update", {"title": title, "text": text, "progress": progress}
        )


def send(message: Any) -> None:
    """In a task: send a JSON value to the app, lost if it is closed."""
    if _worker:
        _android.call_sync("send", {"message": json.dumps(message)})
        return
    for queue in _listeners:
        queue.put_nowait(message)


@asynccontextmanager
async def messages() -> AsyncIterator[AsyncIterator[Any]]:
    """In the app: what the tasks `send()`.

    ```python
    async with background.messages() as messages:
        async for message in messages:
            ...
    ```
    """
    if IS_ANDROID:
        async with _android.stream("messages") as events:
            yield (json.loads(event) async for event in events)
        return
    queue: asyncio.Queue[Any] = asyncio.Queue()

    async def read() -> AsyncIterator[Any]:
        while True:
            yield await queue.get()

    _listeners.add(queue)
    try:
        yield read()
    finally:
        _listeners.discard(queue)


def _find(name: str) -> _Task:
    module, _, path = name.partition(":")
    found: Any = import_module(module)
    for part in path.split("."):
        found = getattr(found, part)
    return found.func


async def _work() -> None:
    """Run what Kotlin asks for, until it says that there is nothing left."""
    tasks: dict[str, asyncio.Task[None]] = {}

    async def run(key: str, name: str, args: str) -> None:
        failed = False
        try:
            _logger.info("%s starts", name)
            await _find(name)(**json.loads(args))
        except asyncio.CancelledError:
            pass
        except Exception:
            failed = True
            _logger.exception("background task %s failed", name)
        finally:
            tasks.pop(key, None)
            with anyio.CancelScope(shield=True):
                await _android.call("done", {"key": key, "failed": failed})
            _logger.info("%s is over", name)

    while (order := await _android.call("next")) is not None:
        key = order["key"]
        if order["stop"]:
            if key in tasks:
                tasks[key].cancel()
        else:
            tasks[key] = asyncio.create_task(run(key, order["name"], order["args"]))


def main() -> int:
    """The background process of Android: called by `crates/android-host`."""
    global _worker
    _worker = True
    threading.current_thread().name = "background"
    asyncio.run(_work())
    return 0
