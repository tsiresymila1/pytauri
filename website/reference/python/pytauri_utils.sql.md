---
outline: [2, 3]
---

# pytauri_utils.sql

SQLite for pytauri-next apps: a Python plugin.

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

::: warning
The frontend can run any SQL on the databases of the
app data directory. Only install this plugin if your frontend is trusted.
:::


## Database <Badge type="info" text="class" /> {#pytauri_utils-sql-database}

```python
class Database
```

**Bases:** `BaseModel`

Body of `sql:close`.

### db <Badge type="info" text="attribute" /> {#pytauri_utils-sql-database-db}

```python
db: str
```

`sqlite:<path>`, relative to the app data directory.

## Query <Badge type="info" text="class" /> {#pytauri_utils-sql-query}

```python
class Query
```

**Bases:** `Database`

Body of `sql:execute` and `sql:select`.

### query <Badge type="info" text="attribute" /> {#pytauri_utils-sql-query-query}

```python
query: str
```

### values <Badge type="info" text="attribute" /> {#pytauri_utils-sql-query-values}

```python
values: list[Union[None, bool, int, float, str]] = []
```

Bound to the `?` placeholders of `query`.

## QueryResult <Badge type="info" text="class" /> {#pytauri_utils-sql-queryresult}

```python
class QueryResult
```

**Bases:** `TypedDict`

Result of `sql:execute`.

### rowsAffected <Badge type="info" text="attribute" /> {#pytauri_utils-sql-queryresult-rowsaffected}

```python
rowsAffected: int
```

### lastInsertId <Badge type="info" text="attribute" /> {#pytauri_utils-sql-queryresult-lastinsertid}

```python
lastInsertId: Optional[int]
```

## Sql <Badge type="info" text="class" /> {#pytauri_utils-sql-sql}

```python
Sql(name: str = 'sql', *, base_dir: Optional[Union[str, Path]] = None)
```

**Bases:** `Plugin`

SQLite databases in the app data directory (stdlib `sqlite3`, in a worker thread).

### path <Badge type="info" text="method" /> {#pytauri_utils-sql-sql-path}

```python
def path(app_handle: Optional[AppHandle], db: str) -> Path
```

The file of `db` (`sqlite:<relative path>`).

### connection <Badge type="info" text="method" /> {#pytauri_utils-sql-sql-connection}

```python
def connection(app_handle: Optional[AppHandle], db: str) -> Generator[sqlite3.Connection, None, None]
```

The shared connection of `db`, locked while in use (autocommit mode).

### execute <Badge type="info" text="method" /> <Badge type="info" text="async" /> {#pytauri_utils-sql-sql-execute}

```python
async def execute(body: Query, app_handle: AppHandle) -> QueryResult
```

`sql:execute`: run a statement, e.g. `INSERT`, `UPDATE`, `CREATE TABLE`.

### select <Badge type="info" text="method" /> <Badge type="info" text="async" /> {#pytauri_utils-sql-sql-select}

```python
async def select(body: Query, app_handle: AppHandle) -> list[dict[str, Any]]
```

`sql:select`: run a query and return its rows as objects.

### close <Badge type="info" text="method" /> <Badge type="info" text="async" /> {#pytauri_utils-sql-sql-close}

```python
async def close(body: Database, app_handle: AppHandle) -> bool
```

`sql:close`: close the connection of `db`; `false` if it was not open.
