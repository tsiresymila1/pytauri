# IPC between Python and JavaScript

::: tip
**See [concepts/ipc](../concepts/ipc.md) for more information.**
:::

::: tip
**Also, see [Async Recipes](../concepts/async.md) for how to work smoothly with async Python code.**
:::

---

The Python IPC API follows the command model of the Rust `tauri` crate. You can use it through [`pytauri.Commands`](/reference/python/pytauri#pytauri-commands).

This tutorial will demonstrate how to use the Python IPC API by rewriting the `fn greet` command in `src-tauri/src/lib.rs` in Python.

## Enable the IPC permission

Python IPC is implemented by the `tauri-plugin-pytauri-next` crate (library name `tauri_plugin_pytauri`, plugin identifier `pytauri-next`).
You need to add it to the dependencies so that you can enable its permission in your capabilities.

```toml [src-tauri/Cargo.toml]
# ...

[dependencies]
# ...
tauri-plugin-pytauri = { package = "tauri-plugin-pytauri-next", version = "0.9" }
```

1. Keep the same version as the `pytauri-next` crate. This is the version at the time of writing this tutorial; there may be a newer one when you use it.

Add the `pytauri-next:default` permission (it allows the `plugin:pytauri-next|pyfunc` command used by `pyInvoke`), see <https://tauri.app/security/capabilities/>:

```json [src-tauri/capabilities/default.json]
{
    // ...
    "permissions": [
        // ...
        "pytauri-next:default"
    ]
}
```

## IPC in python

### install dependencies

PyTauri Next relies on [pydantic](https://github.com/pydantic/pydantic) for serialization and validation, and on [anyio](https://github.com/agronholm/anyio) for `asyncio`/`trio` support.

Therefore, you need to install these dependencies:

```toml [src-tauri/pyproject.toml]
# ...

[project]
# ...
dependencies = [
    # ...
    "pydantic == 2.*",
    "anyio == 4.*"
]
```

::: tip
After adding dependencies, you need to use commands like `uv sync` or `uv pip install` to synchronize your dependency environment.
:::

### add command

see [concepts/ipc](../concepts/ipc.md) for more information.

```python [src-tauri/python/tauri_app/__init__.py]

```

### generate invoke handler for app

```python [src-tauri/python/tauri_app/__init__.py]

import sys

from anyio.from_thread import start_blocking_portal
from pydantic import BaseModel
from pytauri import (
    Commands,
    builder_factory,
    context_factory,
)

commands: Commands = Commands()


class Person(BaseModel):
    name: str


class Greeting(BaseModel):
    message: str


@commands.command()
async def greet(body: Person) -> Greeting:
    return Greeting(
        message=f"Hello, {body.name}! You've been greeted from Python {sys.version}!"
    )




def main() -> int:
    with start_blocking_portal("asyncio") as portal:  # or `trio`
        app = builder_factory().build(
            context=context_factory(),
            # 👇
            invoke_handler=commands.generate_handler(portal),
            # 👆
        )
        exit_code = app.run_return()
        return exit_code
```

## IPC in JavaScript

The npm package `tauri-plugin-pytauri-next-api` provides `pyInvoke`, which works like the [`invoke`](https://tauri.app/reference/javascript/api/namespacecore/#invoke) function of `@tauri-apps/api/core`.

First, install it: `pnpm add tauri-plugin-pytauri-next-api`.

Now, you can invoke the command from your JavaScript code:

```ts [src/main.ts]

```

