---
outline: [2, 3]
---

# pytauri_utils.async_tools

This module provides a set of asynchronous utilities for pytauri.

## AsyncTools <Badge type="info" text="class" /> {#pytauri_utils-async_tools-asynctools}

```python
AsyncTools(portal: BlockingPortal)
```

A utility class for asynchronous tasks in pytauri.

**Example:**

```python
from anyio.from_thread import start_blocking_portal

with (
    start_blocking_portal("asyncio") as portal,  # or `trio`
    AsyncTools(portal) as async_tools,
):
    pass
```

### portal <Badge type="info" text="attribute" /> {#pytauri_utils-async_tools-asynctools-portal}

```python
portal: BlockingPortal = portal
```

The `BlockingPortal` that you pass to the `AsyncTools` constructor.

You can use it **in another thread** to interact with the asynchronous event loop
(because the asynchronous event loop is not thread-safe).
But usually you prefer to use the `AsyncTools.to_sync` or `AsyncTools.to_async`.

::: info Thread safety references
- <https://anyio.readthedocs.io/en/stable/threads.html>
- <https://docs.python.org/3/library/asyncio-task.html#asyncio.run_coroutine_threadsafe>
:::

### task_group <Badge type="info" text="attribute" /> {#pytauri_utils-async_tools-asynctools-task_group}

```python
task_group: TaskGroup
```

A `TaskGroup` instantiated in the `portal` context.

You can use it **in the asynchronous event loop** to spawn a background task.

::: info Note
You can NOT enter/exit the `task_group` context manager directly,
its lifecycle is managed by the `AsyncTools` context manager.
:::

**Example:**

```python
async def command_handler(async_tools: AsyncTools) -> None:
    async_tools.task_group.start_soon(...)  # run in the background
    return
```

### to_sync <Badge type="info" text="method" /> {#pytauri_utils-async_tools-asynctools-to_sync}

```python
def to_sync(cb: Callable[_P, Awaitable[_T]]) -> Callable[_P, _T]
```

Convert an asynchronous callable to a synchronous one.

This is useful when you need to call an async function in a synchronous context,
such as a Tauri callback handler.

::: info Note
The returned function can NOT be called in the thread (asynchronous event loop)
where the `portal` is located.
:::

**Example:**

```python
from anyio import create_memory_object_stream
from pytauri import AppHandle, Event, Listener


async def command_handler(
    app_handle: AppHandle, async_tools: AsyncTools
) -> None:
    send_stream, receive_stream = create_memory_object_stream[str]()

    @async_tools.to_sync
    async def listener(event: Event) -> None:
        async with send_stream:
            await send_stream.send(event.payload)

    Listener.once(app_handle, "foo-event", listener)

    async with receive_stream:
        print("Received: ", await receive_stream.receive())
```

### to_async <Badge type="info" text="method" /> {#pytauri_utils-async_tools-asynctools-to_async}

```python
def to_async(cb: Callable[_P, _T]) -> Callable[_P, Coroutine[None, None, _T]]
```

Convert a synchronous callable to an asynchronous one.

This is useful when you want to run IO/CPU-bound synchronous code
in an asynchronous context.

IO/CPU-bound references:
    - <https://anyio.readthedocs.io/en/stable/threads.html#working-with-threads>
    - <https://docs.python.org/3/library/asyncio-task.html#asyncio.to_thread>

::: info Note
The returned function can only be called in the thread (asynchronous event loop)
where the `portal` is located, but it will run the synchronous code in a separate thread.
:::

**Example:**

```python
from time import sleep


async def command_handler(async_tools: AsyncTools) -> None:
    await async_tools.to_async(sleep)(1.0)  # Run sleep in a separate thread
```
