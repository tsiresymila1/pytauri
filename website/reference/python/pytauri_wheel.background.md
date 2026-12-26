---
outline: [2, 3]
---

# pytauri_wheel.background

Work that goes on when the app is closed: services and periodic tasks.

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

On iOS they run in the app. A service goes on some seconds after the user leaves it, then iOS
suspends it; it only lasts with `service_type = "location"`, while it reads the
[location](/reference/python/pytauri_wheel.location), or `service_type = "mediaPlayback"`, while it plays. iOS
chooses when a periodic task runs, often at night; one that is late runs when the app opens.

On a computer they run in the app, as long as it is open.

## BackgroundService <Badge type="info" text="class" /> {#pytauri_wheel-background-backgroundservice}

```python
BackgroundService(func: _Task, title: str, text: str)
```

Made by [service](/reference/python/pytauri_wheel.background#pytauri_wheel-background-service).

### func <Badge type="info" text="attribute" /> {#pytauri_wheel-background-backgroundservice-func}

```python
func = func
```

### name <Badge type="info" text="attribute" /> {#pytauri_wheel-background-backgroundservice-name}

```python
name = _name(func)
```

### title <Badge type="info" text="attribute" /> {#pytauri_wheel-background-backgroundservice-title}

```python
title = title
```

### text <Badge type="info" text="attribute" /> {#pytauri_wheel-background-backgroundservice-text}

```python
text = text
```

### start <Badge type="info" text="method" /> <Badge type="info" text="async" /> {#pytauri_wheel-background-backgroundservice-start}

```python
async def start(**kwargs: Any = {}) -> None
```

Start it with these arguments (JSON values); nothing if it runs already.

From the open app: Android refuses to start a service from the background.

### stop <Badge type="info" text="method" /> <Badge type="info" text="async" /> {#pytauri_wheel-background-backgroundservice-stop}

```python
async def stop() -> None
```

Cancel it: `finally` blocks run.

### running <Badge type="info" text="method" /> <Badge type="info" text="async" /> {#pytauri_wheel-background-backgroundservice-running}

```python
async def running() -> bool
```

Whether it runs.

## PeriodicTask <Badge type="info" text="class" /> {#pytauri_wheel-background-periodictask}

```python
PeriodicTask(func: _Task, interval: timedelta, network: bool, charging: bool)
```

Made by [every](/reference/python/pytauri_wheel.background#pytauri_wheel-background-every).

### func <Badge type="info" text="attribute" /> {#pytauri_wheel-background-periodictask-func}

```python
func = func
```

### name <Badge type="info" text="attribute" /> {#pytauri_wheel-background-periodictask-name}

```python
name = _name(func)
```

### interval <Badge type="info" text="attribute" /> {#pytauri_wheel-background-periodictask-interval}

```python
interval = interval
```

### network <Badge type="info" text="attribute" /> {#pytauri_wheel-background-periodictask-network}

```python
network = network
```

### charging <Badge type="info" text="attribute" /> {#pytauri_wheel-background-periodictask-charging}

```python
charging = charging
```

### schedule <Badge type="info" text="method" /> <Badge type="info" text="async" /> {#pytauri_wheel-background-periodictask-schedule}

```python
async def schedule() -> None
```

Run it periodically from now on; nothing if it is scheduled already.

### cancel <Badge type="info" text="method" /> <Badge type="info" text="async" /> {#pytauri_wheel-background-periodictask-cancel}

```python
async def cancel() -> None
```

Stop running it.

## every <Badge type="info" text="function" /> {#pytauri_wheel-background-every}

```python
def every(
    *,
    days: float = 0,
    hours: float = 0,
    minutes: float = 0,
    network: bool = False,
    charging: bool = False,
) -> Callable[[_Task], PeriodicTask]
```

Declare a periodic task, that can wait for the network, or for the charger.

## messages <Badge type="info" text="function" /> <Badge type="info" text="async" /> {#pytauri_wheel-background-messages}

```python
async def messages() -> AsyncIterator[AsyncIterator[Any]]
```

In the app: what the tasks `send()`.

```python
async with background.messages() as messages:
    async for message in messages:
        ...
```

## send <Badge type="info" text="function" /> {#pytauri_wheel-background-send}

```python
def send(message: Any) -> None
```

In a task: send a JSON value to the app, lost if it is closed.

## service <Badge type="info" text="function" /> {#pytauri_wheel-background-service}

```python
def service(*, title: str, text: str = '') -> Callable[[_Task], BackgroundService]
```

Declare a service; `title` and `text` are those of its notification.

## update <Badge type="info" text="function" /> {#pytauri_wheel-background-update}

```python
def update(
    *,
    title: Optional[str] = None,
    text: Optional[str] = None,
    progress: Optional[float] = None,
) -> None
```

In a service: change its notification. `progress`, from 0 to 1, shows a bar.
