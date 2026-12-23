# Concurrency & Background Tasks

How Python code runs in an app: long commands, work that runs on its own, a web server,
resources opened for the whole run, and what happens when the app closes.

## How the app runs

The app is **one process**, with these threads:

| Thread | Runs |
|---|---|
| main thread | the windows and the webviews (the OS requires it) |
| the event loop thread (asyncio) | `async def` commands, background tasks, `lifespan` |
| a thread pool | `def` commands, and `anyio.to_thread.run_sync(...)` calls |

Every `async def` command, background task and server shares **one event loop**: they
run concurrently as long as each one `await`s while it waits. Code that blocks the
event loop (a `time.sleep`, a blocking HTTP call, a long computation) freezes all of
them until it returns. Windows stay responsive either way: they are on the main thread.

## A command that takes a long time

Measured on one app (a FastAPI server and a background task running): a command takes
2 seconds; the frontend calls a short command in the meantime.

| The long command | The short command answers in | Others (server, tasks) |
|---|---|---|
| `async def`, waits with `await` | 1 ms | keep running |
| `def` (blocking code) | 1 ms | keep running |
| `async def` + `await anyio.to_thread.run_sync(blocking)` | 3 ms | keep running |
| `async def` with blocking code inside | **1.8 s** | **frozen** |

### The mistake, and its three fixes

```python
@commands.command()
async def wrong() -> None:
    time.sleep(2)  # blocks the event loop: every command, task and server waits
```

An `async def` shares the event loop: it must give it back (`await`) while it waits.
`time.sleep`, `requests.get`, `sqlite3`, reading a big file or a long computation never
do. Python cannot tell in advance which call blocks, so this cannot be fixed for you;
pick the fix that matches the code:

```python
import time

import anyio
import httpx


# 1. The work can be awaited (an async library): keep `async def`, and `await`.
@commands.command()
async def fetch_page(body: str) -> str:
    async with httpx.AsyncClient() as client:  # not `requests`
        return (await client.get(body)).text


# 2. The work is blocking: write a `def` command. It runs in a worker thread.
@commands.command()
def resize_photos(body: Folder) -> int:
    return resize_all(body.path)


# 3. An `async def` with one blocking call: send that call to a thread.
@commands.command()
async def export(body: Report) -> None:
    data = await load(body)
    await anyio.to_thread.run_sync(write_xlsx, data)
```

Rule of thumb: if the call can be written with `await`, use 1; otherwise 2 or 3.

!!! tip "`pytauri-next dev` points at it"
    In `dev`, when the event loop stays blocked for more than 0.25 s, the terminal shows
    the line that blocks it:

    ```text
    the event loop has been blocked for 0.28s: every command, background task and server
    waits. Blocking code in an `async def`? Make it a `def` command, or
    `await anyio.to_thread.run_sync(...)`. Running now:
      File "src-python/my_app/__init__.py", line 61, in wrong
        time.sleep(2)
    ```

- **Report progress** to the frontend with a [channel](calling-frontend.md#channels):
  `channel.send_model(Progress(percent=...))` as the work advances.
- **Heavy Python computation**: a thread keeps the app responsive but runs one thread
  of Python at a time (the GIL); libraries such as NumPy or Pillow release it while they
  compute. The free-threaded build of `pytauri-next-wheel` (Python 3.14t) runs threads
  in parallel.
- **The app closes while a command runs**: the command is cancelled (see below).

## Background tasks

Work that runs on its own (a timer, polling, a file watcher, a server) is an `async`
function given to `run()`. It starts with the app and is cancelled when it closes.

```python
from anyio import sleep
from pytauri_wheel import AppHandle, Emitter, run


async def ticker(app: AppHandle) -> None:
    while True:
        Emitter.emit(app, "tick", Tick(time=now()))
        await sleep(1)


def main() -> int:
    return run(commands, background=[ticker])
```

A task that fails is logged and does not stop the others. To run blocking code in a
task, use `await anyio.to_thread.run_sync(...)`, as in a command. To start work from a
command without waiting for it, give it to a task (an `anyio` memory stream, or a queue
the task reads).

## Lifespan: resources for the whole run

`lifespan` opens what the app needs before it starts and closes it after (like
FastAPI's lifespan). It is entered before any command or background task runs, and
exited after the background tasks have stopped: its cleanup can `await`.

```python
from contextlib import asynccontextmanager

import httpx
from pytauri_wheel import AppHandle, Manager, run


@asynccontextmanager
async def lifespan(app: AppHandle):
    db = await open_database()
    async with httpx.AsyncClient() as client:
        Manager.manage(app, Services(db=db, http=client))  # for the commands: State()
        try:
            yield
        finally:
            await db.close()


def main() -> int:
    return run(commands, background=[ticker], lifespan=lifespan)
```

If entering it fails, `run()` raises the error and the app does not start. Windows,
tray and menus are created in `setup`, not in `lifespan`.

## A FastAPI server

!!! tip "Start with it"
    `pytauri-next new my-app --fastapi` creates `server.py`: FastAPI on `127.0.0.1` with
    a free port and a token per run (other programs and web pages cannot call it), and
    an `api` command that gives the frontend its URL and token.

The server is a background task: it runs on the app's event loop, next to the commands,
so its routes and the commands can share objects without locks.

```python
import uvicorn
from anyio import CancelScope, get_cancelled_exc_class
from fastapi import FastAPI
from pytauri_wheel import AppHandle, run

api = FastAPI()


@api.get("/hello")
async def hello() -> dict[str, str]:
    return {"msg": "hello"}


async def server(app: AppHandle) -> None:
    server = uvicorn.Server(uvicorn.Config(api, host="127.0.0.1", port=8765))
    try:
        await server.serve()
    except get_cancelled_exc_class():
        # the app is closing: stop uvicorn cleanly (closes its port)
        with CancelScope(shield=True):
            await server.shutdown()
        raise


def main() -> int:
    return run(commands, background=[server], lifespan=lifespan)
```

The same rules apply to its routes: `async def` routes must not block, `def` routes run
in a thread. Resources shared by routes and commands go in `lifespan`. The frontend
does not need the server to talk to Python: it uses [commands](calling-python.md).

## When the app closes

The app closes when its last window closes, on `app_handle.exit(code)`, on a signal
(Ctrl+C in the terminal, `kill`, the session ending) or on a restart (`relaunch()` after
an update, `app_handle.request_restart()`). In every case, while the app still runs:

1. the background tasks and the commands still running are **cancelled**:
   `CancelledError` is raised at their next `await`;
2. `lifespan` exits (its cleanup can `await`: it is not cancelled);
3. `run()` returns the exit code.

| Closed by | `run()` returns |
|---|---|
| the last window | `0` |
| `app_handle.exit(code)` | `code` |
| SIGINT (Ctrl+C), SIGTERM, SIGHUP | `128 +` the signal: `130`, `143`, `129` (a second signal exits at once) |
| a restart | the app is relaunched once the cleanup is done |

Steps 1 and 2 have `shutdown_timeout` seconds (5 by default). Whatever does not stop by
then is **abandoned**, with a warning in the log, and the process exits anyway:

- a task that catches `CancelledError` and keeps going;
- a `def` command still in its call (a thread cannot be interrupted): split long work
  into steps, or check `anyio.from_thread.check_cancelled()` between them.

Clean up in `try` / `finally` (or `except get_cancelled_exc_class()`, as the server
below), and keep cleanup short.

```python
async def watcher(app: AppHandle) -> None:
    proc = await anyio.open_process(["my-tool", "--watch"])
    try:
        async for chunk in proc.stdout:  # bytes as they come
            Emitter.emit(app, "output", Output(text=chunk.decode()))
    finally:
        proc.terminate()  # a child process does not stop with the app by itself
```

To restart from Python, call `app_handle.request_restart()` from a background task or
`setup`, not from inside a command: the command's own answer would hold the cleanup
back. `relaunch()` from the frontend has no such limit.

When the process is killed (`kill -9`, the task manager), every thread stops with it and
nothing runs. Child processes (`subprocess`, `multiprocessing`) and threads you start
yourself are yours to stop: in a `finally`, or in `lifespan`. Hot reload
(`pytauri-next dev`) does not restart background tasks or `lifespan`: use `dev --cold`
while you work on them.

## When something fails

An exception in your Python code does not take the app down:

| Where | What happens |
|---|---|
| a command | the frontend's call is rejected with the error (with the traceback in `dev`) |
| a background task | it is logged; the other tasks keep running |
| an event handler: `Listener`, window, menu or tray event, dialog callback | its traceback is printed; the app keeps running |
| `setup` of `run()` | its traceback is logged and `run()` returns `1` |
| entering `lifespan` | `run()` raises it; the app does not start |
| leaving `lifespan` | it is logged |
