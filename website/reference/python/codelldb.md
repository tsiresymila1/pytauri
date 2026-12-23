---
outline: [2, 3]
---

# codelldb

Launch [CodeLLDB] to debug rust code.

[CodeLLDB]: https://marketplace.visualstudio.com/items?itemName=vadimcn.vscode-lldb

**Usage**

::: tip

This package only depends on the Python standard library, so you can integrate it freely.
:::

**Configuring CodeLLDB rpc server**

Please refer to the CodeLLDB documentation to set up the [rpc server](https://github.com/vadimcn/codelldb/blob/master/MANUAL.md#rpc-server),
and add the following content to `.vscode/settings.json`:

```json
{
  "lldb.rpcServer": {
    "host": "localhost",
    "port": 9552,
    "token": "secret",
  }
}
```

**Launching the CodeLLDB debugger from Python**

```python
from codelldb import debug

if True:  # Replace with your condition to debug
    debug(
        host="localhost",
        port=9552,
        token="secret",
    )
```

## debug <Badge type="info" text="function" /> {#codelldb-debug}

```python
def debug(host: str, port: int, token: Optional[str] = None) -> None
```

Launch CodeLLDB to debug rust code.

**Raises**

- `DebugError`: Failed to launch CodeLLDB.
