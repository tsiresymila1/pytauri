"""An app whose shutdown is checked by `test_lifecycle.py`: `MODE` picks the scenario."""

import os
import sys
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

import anyio
from pytauri_wheel import AppHandle, run
from pytauri_wheel.lib import Commands

MODE = os.environ["MODE"]
commands = Commands(Path(__file__).parent)


def log(msg: str) -> None:
    print(msg, flush=True)


@asynccontextmanager
async def lifespan(_: AppHandle) -> AsyncIterator[None]:
    log("lifespan open")
    try:
        yield
    finally:
        await anyio.sleep(0.05)  # cleanup can await
        log("lifespan closed")


async def task(_: AppHandle) -> None:
    try:
        await anyio.sleep_forever()
    finally:
        log("task stopped")


async def stubborn(_: AppHandle) -> None:
    while True:
        try:
            await anyio.sleep(1)
        except anyio.get_cancelled_exc_class():
            pass  # ignores its cancellation


@commands.command()
def blocking() -> None:
    if MODE == "blocking":
        time.sleep(60)


@commands.command()
async def start(app_handle: AppHandle) -> None:
    log("ready")
    if MODE in ("exit", "blocking", "stubborn"):
        await anyio.sleep(0.3)
        app_handle.exit(3)


background = [task, stubborn] if MODE == "stubborn" else [task]
code = run(commands, background=background, lifespan=lifespan, shutdown_timeout=1)
log(f"run returned {code}")
sys.exit(code)
