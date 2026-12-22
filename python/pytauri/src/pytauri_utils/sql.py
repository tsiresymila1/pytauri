"""SQLite for pytauri-next apps: a Python plugin modeled on `tauri-plugin-sql`.

```python
from pytauri import Commands
from pytauri_utils.sql import Sql

commands = Commands()
sql = Sql()
sql.install(commands)
```

```ts
import { pyInvoke } from "tauri-plugin-pytauri-next-api";

const db = "sqlite:app.db"; // relative to the app data directory
await pyInvoke("sql:execute", { db, query: "CREATE TABLE IF NOT EXISTS todo (title TEXT)" });
await pyInvoke("sql:execute", { db, query: "INSERT INTO todo VALUES (?)", values: ["buy milk"] });
const rows = await pyInvoke("sql:select", { db, query: "SELECT * FROM todo" });
```

Python code uses the same connections, e.g. for migrations:

```python
with sql.connection(app_handle, "sqlite:app.db") as conn:
    conn.execute("CREATE TABLE IF NOT EXISTS todo (title TEXT)")
```

!!! warning
    Like `tauri-plugin-sql`, the frontend can run any SQL on the databases of the
    app data directory. Only install this plugin if your frontend is trusted.
"""

import sqlite3
import threading
from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Optional, Union

from anyio import to_thread
from pydantic import BaseModel
from pytauri import AppHandle, Manager
from pytauri.ipc import InvokeException
from typing_extensions import TypedDict

from pytauri_utils.plugin import Plugin

__all__ = ["Database", "Query", "QueryResult", "Sql"]

_PREFIX = "sqlite:"


class Database(BaseModel):
    """Body of `sql:close`."""

    db: str
    """`sqlite:<path>`, relative to the app data directory."""


class Query(Database):
    """Body of `sql:execute` and `sql:select`."""

    query: str
    # pydantic copies mutable defaults, `[]` is safe here
    values: list[Union[None, bool, int, float, str]] = []
    """Bound to the `?` placeholders of `query`."""


class QueryResult(TypedDict):
    """Result of `sql:execute`, the same shape as `tauri-plugin-sql`."""

    rowsAffected: int  # JS naming, like tauri-plugin-sql
    lastInsertId: Optional[int]


class Sql(Plugin):
    """SQLite databases in the app data directory (stdlib `sqlite3`, in a worker thread)."""

    def __init__(self, name: str = "sql", *, base_dir: Optional[Path] = None) -> None:
        """Create the plugin.

        Args:
            name: the command prefix.
            base_dir: where databases live; default: the app data directory.
        """
        super().__init__(name)
        self._base_dir = base_dir
        self._connections: dict[Path, sqlite3.Connection] = {}
        self._lock = threading.Lock()
        self.command("execute")(self.execute)
        self.command("select")(self.select)
        self.command("close")(self.close)

    def path(self, app_handle: Optional[AppHandle], db: str) -> Path:
        """The file of `db` (`sqlite:<relative path>`)."""
        if not db.startswith(_PREFIX):
            raise InvokeException(f"database must start with {_PREFIX!r}, got {db!r}")
        relative = Path(db[len(_PREFIX) :])
        if not relative.parts or relative.is_absolute() or ".." in relative.parts:
            raise InvokeException(
                f"database path must be relative to the app data directory, got {db!r}"
            )
        if self._base_dir is not None:
            base = self._base_dir
        else:
            if app_handle is None:
                raise ValueError("`app_handle` is required without `base_dir`")
            base = Manager.path(app_handle).app_data_dir()
        return base / relative

    @contextmanager
    def connection(
        self, app_handle: Optional[AppHandle], db: str
    ) -> Generator[sqlite3.Connection, None, None]:
        """The shared connection of `db`, locked while in use (autocommit mode)."""
        path = self.path(app_handle, db)
        with self._lock:
            conn = self._connections.get(path)
            if conn is None:
                path.parent.mkdir(parents=True, exist_ok=True)
                conn = sqlite3.connect(
                    path, check_same_thread=False, isolation_level=None
                )
                conn.row_factory = sqlite3.Row
                self._connections[path] = conn
            yield conn

    def _execute(self, app_handle: AppHandle, body: Query) -> QueryResult:
        with self.connection(app_handle, body.db) as conn:
            try:
                cursor = conn.execute(body.query, body.values)
            except sqlite3.Error as e:
                raise InvokeException(f"{type(e).__name__}: {e}") from e
            return {"rowsAffected": cursor.rowcount, "lastInsertId": cursor.lastrowid}

    def _select(self, app_handle: AppHandle, body: Query) -> list[dict[str, Any]]:
        with self.connection(app_handle, body.db) as conn:
            try:
                rows = conn.execute(body.query, body.values).fetchall()
            except sqlite3.Error as e:
                raise InvokeException(f"{type(e).__name__}: {e}") from e
            return [dict(row) for row in rows]

    async def execute(self, body: Query, app_handle: AppHandle) -> QueryResult:
        """`sql:execute`: run a statement, e.g. `INSERT`, `UPDATE`, `CREATE TABLE`."""
        return await to_thread.run_sync(self._execute, app_handle, body)

    async def select(self, body: Query, app_handle: AppHandle) -> list[dict[str, Any]]:
        """`sql:select`: run a query and return its rows as objects."""
        return await to_thread.run_sync(self._select, app_handle, body)

    async def close(self, body: Database, app_handle: AppHandle) -> bool:
        """`sql:close`: close the connection of `db`; `false` if it was not open."""
        path = self.path(app_handle, body.db)
        with self._lock:
            conn = self._connections.pop(path, None)
        if conn is None:
            return False
        conn.close()
        return True
