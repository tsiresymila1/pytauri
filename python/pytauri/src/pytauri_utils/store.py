"""Persistent key-value stores (JSON files) for pytauri-next apps, a Python plugin.

```python
from pytauri import Commands
from pytauri_utils.store import Store

commands = Commands()
store = Store()
store.install(commands)
```

```ts
import { pyInvoke } from "tauri-plugin-pytauri-next-api";

const path = "settings.json"; // relative to the app data directory
await pyInvoke("store:set", { path, key: "theme", value: "dark" });
const theme = await pyInvoke("store:get", { path, key: "theme" }); // "dark", or null
```

Python code shares the same stores:

```python
store.set(app_handle, "settings.json", "theme", "dark")
theme = store.get(app_handle, "settings.json", "theme")
```

Each change is written to disk right away (atomically).
"""

import json
import os
import threading
from pathlib import Path
from typing import Any, Optional, Union, cast

from pydantic import BaseModel, JsonValue
from pytauri import AppHandle, Manager
from pytauri.ipc import InvokeException

from pytauri_utils.plugin import Plugin

__all__ = ["Store", "StoreEntry", "StoreFile", "StoreKey"]


class StoreFile(BaseModel):
    """Body of `store:keys`, `store:entries`, `store:clear`."""

    path: str
    """A `.json` file, relative to the app data directory."""


class StoreKey(StoreFile):
    """Body of `store:get`, `store:has`, `store:delete`."""

    key: str


class StoreEntry(StoreKey):
    """Body of `store:set`."""

    value: JsonValue


class Store(Plugin):
    """JSON key-value stores in the app data directory."""

    def __init__(
        self, name: str = "store", *, base_dir: Optional[Union[str, Path]] = None
    ) -> None:
        """Create the plugin.

        Args:
            name: the command prefix.
            base_dir: where stores live; default: the app data directory.
        """
        super().__init__(name)
        self._base_dir = None if base_dir is None else Path(base_dir)
        self._stores: dict[Path, dict[str, JsonValue]] = {}
        # ponytail: one lock for all stores, per-file locks if it ever contends
        self._lock = threading.Lock()
        for command in ("get", "set", "has", "delete", "keys", "entries", "clear"):
            self.command(command)(getattr(self, f"_cmd_{command}"))

    def path(self, app_handle: Optional[AppHandle], path: str) -> Path:
        """The file of the store `path` (relative, `.json`)."""
        relative = Path(path)
        if (
            relative.suffix != ".json"
            or relative.is_absolute()
            or ".." in relative.parts
        ):
            raise InvokeException(
                f"store path must be a relative `.json` file, got {path!r}"
            )
        if self._base_dir is not None:
            base = self._base_dir
        else:
            if app_handle is None:
                raise ValueError("`app_handle` is required without `base_dir`")
            base = Manager.path(app_handle).app_data_dir()
        return base / relative

    def _load(self, file: Path) -> dict[str, JsonValue]:
        data = self._stores.get(file)
        if data is None:
            loaded: Any = json.loads(file.read_text("utf-8")) if file.is_file() else {}
            if not isinstance(loaded, dict):
                raise InvokeException(f"{file.name} does not hold a JSON object")
            data = self._stores[file] = cast("dict[str, JsonValue]", loaded)
        return data

    @staticmethod
    def _save(file: Path, data: dict[str, JsonValue]) -> None:
        # ponytail: rewrites the whole file on each change, debounce if stores grow big
        file.parent.mkdir(parents=True, exist_ok=True)
        tmp = file.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), "utf-8")
        os.replace(tmp, file)

    def get(self, app_handle: Optional[AppHandle], path: str, key: str) -> JsonValue:
        """The value of `key`, or `None`."""
        with self._lock:
            return self._load(self.path(app_handle, path)).get(key)

    def set(
        self, app_handle: Optional[AppHandle], path: str, key: str, value: JsonValue
    ) -> None:
        """Set `key` and save the store."""
        file = self.path(app_handle, path)
        with self._lock:
            data = self._load(file)
            data[key] = value
            self._save(file, data)

    def delete(self, app_handle: Optional[AppHandle], path: str, key: str) -> bool:
        """Remove `key` and save the store; `False` if it was not there."""
        file = self.path(app_handle, path)
        with self._lock:
            data = self._load(file)
            if key not in data:
                return False
            del data[key]
            self._save(file, data)
            return True

    def entries(self, app_handle: Optional[AppHandle], path: str) -> dict[str, Any]:
        """A copy of the whole store."""
        with self._lock:
            return dict(self._load(self.path(app_handle, path)))

    def clear(self, app_handle: Optional[AppHandle], path: str) -> None:
        """Remove every key and save the store."""
        file = self.path(app_handle, path)
        with self._lock:
            data = self._load(file)
            data.clear()
            self._save(file, data)

    # --- commands (small local files: run on the event loop) ------------------

    async def _cmd_get(self, body: StoreKey, app_handle: AppHandle) -> JsonValue:
        return self.get(app_handle, body.path, body.key)

    async def _cmd_set(self, body: StoreEntry, app_handle: AppHandle) -> None:
        self.set(app_handle, body.path, body.key, body.value)

    async def _cmd_has(self, body: StoreKey, app_handle: AppHandle) -> bool:
        return body.key in self.entries(app_handle, body.path)

    async def _cmd_delete(self, body: StoreKey, app_handle: AppHandle) -> bool:
        return self.delete(app_handle, body.path, body.key)

    async def _cmd_keys(self, body: StoreFile, app_handle: AppHandle) -> list[str]:
        return list(self.entries(app_handle, body.path))

    async def _cmd_entries(
        self, body: StoreFile, app_handle: AppHandle
    ) -> dict[str, Any]:
        return self.entries(app_handle, body.path)

    async def _cmd_clear(self, body: StoreFile, app_handle: AppHandle) -> None:
        self.clear(app_handle, body.path)
