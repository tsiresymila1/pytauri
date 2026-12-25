"""`pytauri_wheel.background`: on a computer, and what the background process of Android does."""

import asyncio
import json
from typing import Any

import pytest
from pytauri_wheel import background

done: list[Any] = []


@background.service(title="Count")
async def count(until: int) -> None:
    """Send its progress, until cancelled after `until`."""
    try:
        for n in range(until):
            background.send(n)
            await asyncio.sleep(0)
        await asyncio.sleep(60)
    finally:
        done.append("stopped")


@background.every(hours=1)
async def broken() -> None:
    """Fail."""
    done.append("ran")
    raise RuntimeError("expected")


@pytest.fixture(autouse=True)
def _clear() -> None:
    done.clear()


def test_a_service_on_a_computer() -> None:
    async def main() -> None:
        async with background.messages() as messages:
            await count.start(until=2)
            await count.start(until=2)  # once
            assert [await messages.__anext__(), await messages.__anext__()] == [0, 1]
            assert await count.running()
            await count.stop()
            assert not await count.running()

    asyncio.run(main())
    assert done == ["stopped"]


def test_a_periodic_task_survives_its_errors() -> None:
    async def main() -> None:
        await broken.schedule()
        await asyncio.sleep(0.01)
        assert not background._desktop[broken.name].done()
        await broken.cancel()

    asyncio.run(main())
    assert done == ["ran"]


def test_the_background_process(monkeypatch: pytest.MonkeyPatch) -> None:
    name = count.name
    orders: list[Any] = [
        {"key": name, "name": name, "args": json.dumps({"until": 1}), "stop": False},
        {"key": "x", "name": broken.name, "args": "{}", "stop": False},
        {"key": name, "stop": True},
    ]
    finished: list[Any] = []

    async def call(command: str, args: Any = None) -> Any:
        await asyncio.sleep(0.01)
        if command == "next":
            return orders.pop(0) if orders else None
        finished.append((args["key"], args["failed"]))
        return None

    monkeypatch.setattr(background._android, "call", call)

    async def main() -> None:
        await background._work()
        await asyncio.sleep(0.05)

    asyncio.run(main())
    assert sorted(finished) == sorted([(name, False), ("x", True)])
    assert done == ["ran", "stopped"]


def test_a_task_can_be_found_by_its_name() -> None:
    def local() -> Any:
        async def inner() -> None: ...

        return inner

    with pytest.raises(ValueError, match="global"):
        background.service(title="x")(local())
    with pytest.raises(ValueError, match="15 minutes"):
        background.every(minutes=5)
