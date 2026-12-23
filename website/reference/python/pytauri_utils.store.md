---
outline: [2, 3]
---

# pytauri_utils.store

Persistent key-value stores (JSON files) for pytauri-next apps, a Python plugin.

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

## Store <Badge type="info" text="class" /> {#pytauri_utils-store-store}

```python
Store(name: str = 'store', *, base_dir: Optional[Union[str, Path]] = None)
```

**Bases:** `Plugin`

JSON key-value stores in the app data directory.

### path <Badge type="info" text="method" /> {#pytauri_utils-store-store-path}

```python
def path(app_handle: Optional[AppHandle], path: str) -> Path
```

The file of the store `path` (relative, `.json`).

### get <Badge type="info" text="method" /> {#pytauri_utils-store-store-get}

```python
def get(app_handle: Optional[AppHandle], path: str, key: str) -> JsonValue
```

The value of `key`, or `None`.

### set <Badge type="info" text="method" /> {#pytauri_utils-store-store-set}

```python
def set(app_handle: Optional[AppHandle], path: str, key: str, value: JsonValue) -> None
```

Set `key` and save the store.

### delete <Badge type="info" text="method" /> {#pytauri_utils-store-store-delete}

```python
def delete(app_handle: Optional[AppHandle], path: str, key: str) -> bool
```

Remove `key` and save the store; `False` if it was not there.

### entries <Badge type="info" text="method" /> {#pytauri_utils-store-store-entries}

```python
def entries(app_handle: Optional[AppHandle], path: str) -> dict[str, Any]
```

A copy of the whole store.

### clear <Badge type="info" text="method" /> {#pytauri_utils-store-store-clear}

```python
def clear(app_handle: Optional[AppHandle], path: str) -> None
```

Remove every key and save the store.

## StoreEntry <Badge type="info" text="class" /> {#pytauri_utils-store-storeentry}

```python
class StoreEntry
```

**Bases:** `StoreKey`

Body of `store:set`.

### value <Badge type="info" text="attribute" /> {#pytauri_utils-store-storeentry-value}

```python
value: JsonValue
```

## StoreFile <Badge type="info" text="class" /> {#pytauri_utils-store-storefile}

```python
class StoreFile
```

**Bases:** `BaseModel`

Body of `store:keys`, `store:entries`, `store:clear`.

### path <Badge type="info" text="attribute" /> {#pytauri_utils-store-storefile-path}

```python
path: str
```

A `.json` file, relative to the app data directory.

## StoreKey <Badge type="info" text="class" /> {#pytauri_utils-store-storekey}

```python
class StoreKey
```

**Bases:** `StoreFile`

Body of `store:get`, `store:has`, `store:delete`.

### key <Badge type="info" text="attribute" /> {#pytauri_utils-store-storekey-key}

```python
key: str
```
