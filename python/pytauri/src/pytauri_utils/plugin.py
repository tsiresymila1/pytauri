"""Python plugins: reusable groups of commands, named `<plugin>:<command>`.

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
"""

import re
from typing import Any, Callable, Optional, TypeVar

from pytauri.ipc import Commands

__all__ = ["Plugin"]

_F = TypeVar("_F", bound=Callable[..., Any])
_NAME_RE = re.compile(r"[a-z][a-z0-9]*(-[a-z0-9]+)*")


class Plugin:
    """A reusable group of commands, invoked from JS as `pyInvoke("<name>:<command>")`."""

    name: str
    """The command prefix."""
    commands: Commands
    """The plugin's commands, named `<name>:<command>`."""

    def __init__(self, name: str) -> None:
        """Create a plugin; `name` is the command prefix, e.g. `sql`."""
        if not _NAME_RE.fullmatch(name):
            raise ValueError(
                f"invalid plugin name {name!r}: use lowercase letters, digits and '-'"
            )
        self.name = name
        # records input/output types, for the TypeScript client of `pytauri-next gen-ts`
        self.commands = Commands(experimental_gen_ts=True)

    def command(self, command: Optional[str] = None, /) -> Callable[[_F], _F]:
        """Register a command as `<name>:<command or function name>`."""

        def register(func: _F) -> _F:
            self.commands.command(f"{self.name}:{command or func.__name__}")(func)
            return func

        return register

    def install(self, commands: Commands, /) -> None:
        """Add the plugin's commands to the app's `commands`."""
        duplicated = commands.keys() & self.commands.keys()
        if duplicated:
            raise ValueError(f"commands already registered: {sorted(duplicated)}")
        commands.update(self.commands)
        mine = getattr(self.commands, "_experimental_gen_ts", None)
        theirs = getattr(commands, "_experimental_gen_ts", None)
        if mine and theirs is not None:
            theirs.update(mine)
