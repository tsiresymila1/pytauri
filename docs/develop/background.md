# Background Tasks

Commands run when the frontend calls them. Work that runs on its own (a timer, polling,
a file watcher, a web server...) goes in a **background task**: an `async` function
given to `run()`.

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

## How the app runs

| Thread | Runs |
|---|---|
| main thread | the windows and the webview (the OS requires it) |
| the event loop thread | `async def` commands and the background tasks (asyncio) |
| a thread pool | `def` commands, so that they don't block the event loop |

Background tasks share the event loop of the commands: they can use the same objects
without locks, as long as they don't block (use `await`, or `anyio.to_thread.run_sync`
for blocking calls).

## When the app closes

The app closes when its last window closes, or on `app_handle.exit(code)` (from a
command, a menu, a background task...). Before it stops, `run()` **cancels** the
background tasks and the commands still running, waits for them (up to
`shutdown_timeout`, 5 seconds), then returns the exit code: `run()` returns `code`, and
`0` when the last window closed. A cancelled command gets no answer: its window is
closing.

Hot reload (`pytauri-next dev`) does not restart the background tasks: use `dev --cold`
while you work on one.

When the process is killed (`kill -9`, the task manager), every thread stops with it:
the app is a single process. Only processes you start yourself (`subprocess`,
`multiprocessing`) can outlive it: stop them in a `try` / `finally` in your task.

## When something fails

An exception in your Python code does not take the app down:

| Where | What happens |
|---|---|
| a command | the frontend's call is rejected with the error (with the traceback in `dev`) |
| a background task | it is logged; the other tasks keep running |
| an event handler: `Listener`, window, menu or tray event, dialog callback | its traceback is printed; the app keeps running |
| `setup` of `run()` | its traceback is logged and `run()` returns `1` |

## Example: a FastAPI server

!!! tip "Start with it"
    `pytauri-next new my-app --fastapi` creates `server.py`: FastAPI on `127.0.0.1` with
    a free port and a token per run (other programs and web pages cannot call it), and
    an `api` command that gives the frontend its URL and token.

A web API next to the app, on the same event loop, e.g. for other programs on the
machine:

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
    return run(commands, background=[server])
```

The frontend does not need it to talk to Python: it uses [commands](calling-python.md).
