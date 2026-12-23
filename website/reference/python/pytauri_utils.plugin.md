---
outline: [2, 3]
---

# pytauri_utils.plugin

Python plugins: reusable groups of commands, named `<plugin>:<command>`.

```python
from pytauri import Commands
from pytauri_utils.plugin import Plugin

counter = Plugin("counter")


@counter.command()
async def increment(body: int) -> int:
    return body + 1


commands = Commands()
counter.install(commands)  # JS: `pyInvoke("counter:increment", 41)`
```

## Plugin <Badge type="info" text="class" /> {#pytauri_utils-plugin-plugin}

```python
Plugin(name: str)
```

A reusable group of commands, invoked from JS as `pyInvoke("<name>:<command>")`.

### name <Badge type="info" text="attribute" /> {#pytauri_utils-plugin-plugin-name}

```python
name: str = name
```

The command prefix.

### commands <Badge type="info" text="attribute" /> {#pytauri_utils-plugin-plugin-commands}

```python
commands: Commands = Commands(experimental_gen_ts=True)
```

The plugin's commands, named `<name>:<command>`.

### command <Badge type="info" text="method" /> {#pytauri_utils-plugin-plugin-command}

```python
def command(command: Optional[str] = None, /) -> Callable[[_F], _F]
```

Register a command as `<name>:<command or function name>`.

### install <Badge type="info" text="method" /> {#pytauri_utils-plugin-plugin-install}

```python
def install(commands: Commands, /) -> None
```

Add the plugin's commands to the app's `commands`.
