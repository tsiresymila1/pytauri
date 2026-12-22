# IPC between Python and JavaScript

!!! tip
    **See [concepts/ipc](../concepts/ipc.md) for more information.**

!!! tip
    **Also, see [Async Recipes](../concepts/async.md) for how to work smoothly with async Python code.**

---

The Python IPC API follows the command model of the Rust `tauri` crate. You can use it through [pytauri.Commands][].

This tutorial will demonstrate how to use the Python IPC API by rewriting the `fn greet` command in `src-tauri/src/lib.rs` in Python.

## Enable the IPC permission

Python IPC is implemented by the `tauri-plugin-pytauri-next` crate (library name `tauri_plugin_pytauri`, plugin identifier `pytauri-next`).
You need to add it to the dependencies so that you can enable its permission in your capabilities.

```toml title="src-tauri/Cargo.toml"
# ...

[dependencies]
# ...
tauri-plugin-pytauri = { package = "tauri-plugin-pytauri-next", version = "0.9" }  # (1)!
```

1. Keep the same version as the `pytauri-next` crate. This is the version at the time of writing this tutorial; there may be a newer one when you use it.

Add the `pytauri-next:default` permission (it allows the `plugin:pytauri-next|pyfunc` command used by `pyInvoke`), see <https://tauri.app/security/capabilities/>:

```json title="src-tauri/capabilities/default.json"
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

```toml title="src-tauri/pyproject.toml"
# ...

[project]
# ...
dependencies = [
    # ...
    "pydantic == 2.*",
    "anyio == 4.*"
]
```

!!! tip
    After adding dependencies, you need to use commands like `uv sync` or `uv pip install` to synchronize your dependency environment.

### add command

see [concepts/ipc](../concepts/ipc.md) for more information.

```python title="src-tauri/python/tauri_app/__init__.py"
--8<-- "docs_src/tutorial/invoke_handler.py:command"
```

### generate invoke handler for app

```python title="src-tauri/python/tauri_app/__init__.py"
--8<-- "docs_src/tutorial/invoke_handler.py"
```

## IPC in JavaScript

The npm package `tauri-plugin-pytauri-next-api` provides `pyInvoke`, which works like the [`invoke`](https://tauri.app/reference/javascript/api/namespacecore/#invoke) function of `@tauri-apps/api/core`.

First, install it: `#!bash pnpm add tauri-plugin-pytauri-next-api`.

Now, you can invoke the command from your JavaScript code:

```ts title="src/main.ts"
--8<-- "docs_src/tutorial/cammand.ts:invoke"
```
