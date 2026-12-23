from contextlib import asynccontextmanager
from typing import Any
from unittest.mock import MagicMock

import anyio
import pytest
from pytauri_wheel import lib


def test_lifespan_wraps_background_tasks() -> None:
    events: list[str] = []

    @asynccontextmanager
    async def lifespan(_: Any):
        events.append("open")
        yield
        await anyio.sleep(0.01)  # cleanup awaits: not cancelled with the tasks
        events.append("close")

    async def task(_: Any) -> None:
        events.append("task")
        try:
            await anyio.sleep_forever()
        finally:
            events.append("task stopped")

    async def main() -> None:
        async with anyio.create_task_group() as group:
            scope = await group.start(lib._supervise, [task], MagicMock(), lifespan)  # pyright: ignore[reportPrivateUsage]
            await anyio.sleep(0.01)
            scope.cancel()

    anyio.run(main)
    assert events == ["open", "task", "task stopped", "close"]


def test_lifespan_error_on_enter_is_raised() -> None:
    @asynccontextmanager
    async def lifespan(_: Any):
        raise RuntimeError("no db")
        yield

    async def main() -> None:
        async with anyio.create_task_group() as group:
            with pytest.raises(RuntimeError, match="no db"):
                await group.start(lib._supervise, [], MagicMock(), lifespan)  # pyright: ignore[reportPrivateUsage]

    anyio.run(main)


def test_watchdog_points_at_blocking_code(caplog: pytest.LogCaptureFixture) -> None:
    import asyncio  # noqa: PLC0415
    import threading  # noqa: PLC0415
    import time  # noqa: PLC0415

    loop = asyncio.new_event_loop()
    thread = threading.Thread(target=loop.run_forever, daemon=True)
    thread.start()

    def blocking_line() -> None:
        time.sleep(0.6)  # the line the warning must show

    stop = lib._watch_event_loop(loop, thread, threshold=0.2)  # pyright: ignore[reportPrivateUsage]
    time.sleep(0.1)
    loop.call_soon_threadsafe(blocking_line)
    time.sleep(0.8)
    stop()
    loop.call_soon_threadsafe(loop.stop)
    thread.join(1)
    warnings = [r.getMessage() for r in caplog.records if "blocked" in r.getMessage()]
    assert len(warnings) == 1  # once per blocking call
    assert "time.sleep(0.6)" in warnings[0]
