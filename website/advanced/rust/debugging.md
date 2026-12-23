# Debugging

## Runtime Information

You can use the following APIs to inspect the current runtime configuration:

- [pytauri.IS_DEV](/reference/python/pytauri#pytauri-is_dev): Indicates if the native runtime runs in development mode
- [pytauri.VERSION](/reference/python/pytauri#pytauri-version): The version of the `tauri` crate used by the native runtime
- [pytauri.webview_version](/reference/python/pytauri#pytauri-webview_version): The current version of the webview

## Debug in VSCode

### Python

Refer to <https://code.visualstudio.com/docs/python/debugging#_debugging-by-attaching-over-a-network-connection>.

#### Dependencies

First, install the [`Python Debugger` extension](https://marketplace.visualstudio.com/items?itemName=ms-python.debugpy) in VSCode.

Then, add [`debugpy`](https://github.com/microsoft/debugpy) as your python [development dependency](https://docs.astral.sh/uv/concepts/projects/dependencies/#development-dependencies>) and install it:

```toml [src-tauri/pyproject.toml]
# ...

[dependency-groups]
dev = [
    # ...
    "debugpy == 1.*"
]
```

#### Configure `launch.json`

Refer to <https://code.visualstudio.com/docs/python/debugging#_initialize-configurations>.

Add the following configuration:

```json [.vscode/launch.json]
{
    "version": "0.2.0",
    "configurations": [
        {
            "name": "Python Debugger: Remote Attach",
            "type": "debugpy",
            "request": "attach",
            "connect": {
                "host": "localhost",
                "port": 5678
            },
        },
    ]
}
```

### Rust

Refer to <https://github.com/vadimcn/codelldb/blob/v1.11.5/MANUAL.md#attaching-to-a-running-process>.

#### Dependencies

First, install the [`CodeLLDB` extension](https://marketplace.visualstudio.com/items?itemName=vadimcn.vscode-lldb) in VSCode.

Then, add [`codelldb`][codelldb] as your python [development dependency](https://docs.astral.sh/uv/concepts/projects/dependencies/#development-dependencies) and install it:

```toml [src-tauri/pyproject.toml]
# ...

[dependency-groups]
dev = [
    # ...
    "codelldb == 0.1.*"
]
```

1. This is the version at the time of writing this tutorial. There may be a newer version of pytauri available when you use it.

#### Configure `settings.json`

Refer to <https://github.com/vadimcn/codelldb/blob/v1.11.5/MANUAL.md#rpc-server>.

Add the following configuration:

```json [.vscode/settings.json]
{
    "lldb.rpcServer": {
        "host": "localhost",
        "port": 9552,
        "token": "secret",
    },
}
```

### Start Debugging

Add the following code to your app:

```python [src-tauri/python/tauri_app/__main__.py]
"""The main entry point for the app."""

from os import environ

if environ.get("PYTAURI_DEBUG_PY") == "1":
    import debugpy  # pyright: ignore[reportMissingTypeStubs]

    debugpy.listen(5678)
    print("Waiting for debugger to attach...")
    # debugpy.wait_for_client()


if environ.get("PYTAURI_DEBUG_RS") == "1":
    import codelldb

    codelldb.debug(host="localhost", port=9552, token="secret")

# -- main ---------------------------------------------------------------------

import sys
from multiprocessing import freeze_support

from tauri_app import main

# - If you don't use `multiprocessing`, you can remove this line.
# - If you do use `multiprocessing` but without this line,
#   you will get endless spawn loop of your application process.
#   See: <https://pyinstaller.org/en/v6.11.1/common-issues-and-pitfalls.html#multi-processing>.
freeze_support()

sys.exit(main())
```

Start your app with `pnpm tauri dev`.

::: info Python-only projects
`uv run pytauri-next dev` calls the `main()` of your package directly (not `__main__.py`), so put the debugging code at the start of `main()` in `src-python/<package>/__init__.py`, then start the app with the same environment variables and `uv run pytauri-next dev` instead of `pnpm tauri dev`.
:::

:::tabs
== windows
```powershell
$env:PYTAURI_DEBUG_PY = "1"
$env:PYTAURI_DEBUG_RS = "1"
pnpm tauri dev
```
== unix
```bash
export PYTAURI_DEBUG_PY="1"
export PYTAURI_DEBUG_RS="1"
pnpm tauri dev
```
:::

When you see the `"Waiting for debugger to attach..."` output, you can attach the `Python Debugger` to your app to start debugging Python code:

![debugging](https://github.com/user-attachments/assets/d8d3763d-0285-4265-b071-8cdcd5921efa)

The `CodeLLDB` debugger will automatically attach to your app; you do not need to start it manually.

