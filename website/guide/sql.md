# SQL

`pytauri_utils.sql.Sql` gives the frontend SQLite databases stored in the app data
directory. It uses the standard library `sqlite3` and runs queries in a worker thread.

::: warning
The frontend can run **any SQL** on the databases of the
app data directory. Only install this plugin if your frontend is trusted (it is
when it ships with your app and loads no remote content).
:::

## Install

```bash
uv run pytauri-next add sql     # enables `[plugins.sql]` in app.toml
```

or, to use the connections from Python too (migrations, background tasks...), create it
in code:

```python
from pytauri_utils.sql import Sql

sql = Sql()
sql.install(commands)
```

## Use from the frontend

```ts
import { pyInvoke } from "pytauri-next";

const db = "sqlite:app.db"; // relative to the app data directory

await pyInvoke("sql:execute", {
  db,
  query: "CREATE TABLE IF NOT EXISTS todo (id INTEGER PRIMARY KEY, title TEXT)",
});

const { rowsAffected, lastInsertId } = await pyInvoke<{
  rowsAffected: number;
  lastInsertId: number | null;
}>("sql:execute", { db, query: "INSERT INTO todo (title) VALUES (?)", values: ["buy milk"] });

const rows = await pyInvoke<{ id: number; title: string }[]>("sql:select", {
  db,
  query: "SELECT * FROM todo WHERE title LIKE ?",
  values: ["%milk%"],
});

await pyInvoke("sql:close", { db });
```

## Commands

| Command | Body | Returns |
|---|---|---|
| `sql:execute` | `{ db, query, values? }` | `{ rowsAffected, lastInsertId }` |
| `sql:select` | `{ db, query, values? }` | rows, as objects keyed by column |
| `sql:close` | `{ db }` | `true`, or `false` if it was not open |

- `db` is `sqlite:<relative path>`; absolute paths and `..` are rejected.
- `values` are bound to the `?` placeholders: `null`, booleans, numbers, strings.
- Connections are opened on first use, shared, and in autocommit mode. Use
  `BEGIN` / `COMMIT` statements for transactions.
- SQL errors reject the promise with `"<ErrorType>: <message>"`.

## Use from Python

Python code shares the same connections, e.g. for migrations at startup:

```python
with sql.connection(app.handle(), "sqlite:app.db") as conn:
    conn.execute("CREATE TABLE IF NOT EXISTS todo (id INTEGER PRIMARY KEY, title TEXT)")
```

## Options

```python
Sql(name="db")                     # commands become `db:execute`, ...
Sql(base_dir=Path("/tmp/my-app"))  # store databases elsewhere
```

API: [`pytauri_utils.sql`](/reference/python/pytauri_utils.sql).

