# Events & Channels

Two mechanisms push data from Python to the frontend:

- **Channels**: a stream of values for *one* command call (progress, download chunks...).
  Ordered and fast.
- **Events**: fire-and-forget messages to *every* listener (or to one window), from
  anywhere: a command, a background task, a callback.

## Channels

The frontend passes a `Channel` as the command body; Python sends values into it:

```python
from anyio import sleep
from pydantic import RootModel
from pytauri.ipc import JavaScriptChannelId
from pytauri.webview import WebviewWindow

Progress = RootModel[int]


@commands.command()
async def count(
    body: JavaScriptChannelId[Progress], webview_window: WebviewWindow
) -> None:
    channel = body.channel_on(webview_window.as_ref_webview())
    for i in range(1, 11):
        channel.send_model(Progress(i))
        await sleep(0.2)
```

```ts
import { Channel, pyInvoke } from "pytauri-next";

const onProgress = new Channel<number>((n) => console.log(`progress: ${n}`));
await pyInvoke("count", onProgress);
```

To send a channel *and* other arguments, put the channel id in a model field:

```python
class Download(BaseModel):
    url: str
    channel: JavaScriptChannelId[Progress]


@commands.command()
async def download(body: Download, webview_window: WebviewWindow) -> None:
    channel = body.channel.channel_on(webview_window.as_ref_webview())
    ...
```

```ts
await pyInvoke("download", { url, channel: new Channel<number>(onProgress) });
```

Use `channel.send(bytes)` for raw binary data.

## Events

### Emit from Python

```python
from pydantic import BaseModel
from pytauri import AppHandle, Emitter, EventTarget


class Tick(BaseModel):
    time: str


def notify(app_handle: AppHandle) -> None:
    # to every window
    Emitter.emit(app_handle, "tick", Tick(time="12:00"))
    # to one window only
    Emitter.emit_to(app_handle, EventTarget.WebviewWindow("main"), "tick", Tick(time="12:00"))
```

### Listen in the frontend

```ts
import { listen } from "pytauri-next";

const unlisten = await listen<{ time: string }>("tick", (e) => {
  console.log(e.payload.time);
});
// later: unlisten();
```

### Typed events

Declare the event on your `Commands` and `pytauri-next gen-ts` types it for the frontend:

```python
@commands.event("tick")
class Tick(BaseModel):
    time: str
```

```ts
import { on } from "./client/events"; // next to the generated apiClient.ts

await on("tick", (e) => console.log(e.payload.time)); // `e.payload` is a `Tick`
```

### Listen in Python

The frontend can `emit()` too, and Python can listen with `Listener`:

```python
from pytauri import Event, Listener


def on_ping(event: Event) -> None:
    print("frontend says", event.payload)  # a JSON string


Listener.listen(app_handle, "ping", on_ping)
```

```ts
import { emit } from "pytauri-next";
await emit("ping", { hello: "python" });
```

::: warning
Listener handlers have the same restrictions as [App.run](/reference/python/pytauri#pytauri-app-run)
callbacks: keep them short and non-blocking, and hand longer work over to the
event loop with the portal (see below).
:::

## Background tasks

Commands only run when called. For work that runs on its own (polling, timers, file
watching), start a task on the app's event loop in `main()`:

```python
from anyio import sleep
from datetime import datetime


async def ticker(app_handle: AppHandle) -> None:
    while True:
        Emitter.emit(app_handle, "tick", Tick(time=datetime.now().strftime("%H:%M:%S")))
        await sleep(1)


def main() -> int:
    with start_blocking_portal("asyncio") as portal:
        app = builder_factory().build(
            context=context_factory(APP_DIR),
            invoke_handler=commands.generate_handler(portal),
        )
        background = portal.start_task_soon(ticker, app.handle())
        try:
            return app.run_return()
        finally:
            background.cancel()
```

