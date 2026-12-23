---
outline: [2, 3]
---

# pytauri_utils.log

Log files for pytauri-next apps: Python's `logging` and the frontend, in one file.

Enable it in `app.toml`:

```toml
[plugins.log]
level = "INFO"            # of the root logger
# dir = "/custom/dir"     # default: the app's log directory
```

or in code: `Log(level="DEBUG", app_config=...).install(commands)`.

The file is `<app log dir>/app.log` (macOS `~/Library/Logs/<identifier>/`, Linux
`~/.local/share/<identifier>/logs/`, Windows `%LOCALAPPDATA%\\<identifier>\\logs\\`),
rotated at `max_bytes`. The frontend writes with `log:write` and reads the end of the
file with `log:tail`.

## Log <Badge type="info" text="class" /> {#pytauri_utils-log-log}

```python
Log(
    name: str = 'log',
    *,
    level: Union[Level, int] = 'INFO',
    dir: Optional[Union[str, Path]] = None,
    file: str = 'app.log',
    max_bytes: int = 1000000,
    backups: int = 3,
    app_config: Optional[dict[str, Any]] = None,
)
```

**Bases:** `Plugin`

A rotating log file for the app's Python code and its frontend.

### path <Badge type="info" text="attribute" /> {#pytauri_utils-log-log-path}

```python
path = directory / file
```

The current log file.

### write <Badge type="info" text="method" /> <Badge type="info" text="async" /> {#pytauri_utils-log-log-write}

```python
async def write(body: LogLine) -> None
```

`log:write`: log a frontend message (logger `frontend`).

### tail <Badge type="info" text="method" /> <Badge type="info" text="async" /> {#pytauri_utils-log-log-tail}

```python
async def tail(body: Tail) -> list[str]
```

`log:tail`: the last `lines` lines of the log file.

## LogLine <Badge type="info" text="class" /> {#pytauri_utils-log-logline}

```python
class LogLine
```

**Bases:** `BaseModel`

Body of `log:write`.

### message <Badge type="info" text="attribute" /> {#pytauri_utils-log-logline-message}

```python
message: str
```

### level <Badge type="info" text="attribute" /> {#pytauri_utils-log-logline-level}

```python
level: Level = 'INFO'
```

## Tail <Badge type="info" text="class" /> {#pytauri_utils-log-tail}

```python
class Tail
```

**Bases:** `BaseModel`

Body of `log:tail`.

### lines <Badge type="info" text="attribute" /> {#pytauri_utils-log-tail-lines}

```python
lines: int = 200
```

## app_log_dir <Badge type="info" text="function" /> {#pytauri_utils-log-app_log_dir}

```python
def app_log_dir(identifier: str) -> Path
```

The OS's log directory of the app `identifier` (like Tauri's `app_log_dir`).
