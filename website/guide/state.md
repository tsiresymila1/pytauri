# State

Share objects (a config, a database pool, a cache...) between commands with the app's
managed state.

## Manage

Register one object per type, typically once the app is built:

```python
from dataclasses import dataclass
from pytauri import Manager


@dataclass
class Counter:
    value: int = 0


def main() -> int:
    with start_blocking_portal("asyncio") as portal:
        app = builder_factory().build(
            context=context_factory(APP_DIR),
            invoke_handler=commands.generate_handler(portal),
        )
        Manager.manage(app.handle(), Counter())
        return app.run_return()
```

## Inject into commands

Annotate any parameter with `Annotated[T, State()]`:

```python
from typing import Annotated
from pytauri import State


@commands.command()
async def increment(counter: Annotated[Counter, State()]) -> int:
    counter.value += 1
    return counter.value
```

The state must be managed before the command is invoked, or the call is rejected.

## Access from anywhere

```python
counter = Manager.state(app_handle, Counter)
```

::: tip
Commands run concurrently on the event loop, and `def` commands in worker threads.
Protect mutable state with an `anyio.Lock` (async) or `threading.Lock` (threads)
when updates are not atomic.
:::

More: [state management tutorial](../advanced/rust/state-management.md),
[`pytauri.State`](/reference/python/pytauri#pytauri-state), [`pytauri.Manager.manage`](/reference/python/pytauri#pytauri-manager-manage).

