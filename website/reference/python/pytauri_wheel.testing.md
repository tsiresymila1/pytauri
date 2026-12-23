---
outline: [2, 3]
---

# pytauri_wheel.testing

Test helpers for pytauri apps: call commands without a window, and drive a bundled app.

Enable the fixtures in `conftest.py`:

    pytest_plugins = ["pytauri_wheel.testing"]

Then in a test:

    from pytauri_wheel.testing import invoke

    def test_greet(commands, app_handle):
        assert invoke(commands, "greet", {"name": "Ada"}, app_handle=app_handle) == "Hello, Ada!"

`commands` is your app's `pytauri.Commands` instance; provide it with a fixture in your `conftest.py`.

## E2EReport <Badge type="info" text="attribute" /> {#pytauri_wheel-testing-e2ereport}

```python
E2EReport = dict[str, Any]
```

## app_handle <Badge type="info" text="function" /> {#pytauri_wheel-testing-app_handle}

```python
def app_handle() -> MagicMock
```

A stand-in `AppHandle` for commands that take one; it does nothing.

## e2e_run <Badge type="info" text="function" /> {#pytauri_wheel-testing-e2e_run}

```python
def e2e_run() -> Callable[..., E2EReport]
```

Fixture: `run(package=..., executable=None, driver=None)` for a bundled app.

Defaults come from the env vars `PYTAURI_E2E_APP` (executable) and `PYTAURI_E2E_DRIVER` (driver script).

## invoke <Badge type="info" text="function" /> {#pytauri_wheel-testing-invoke}

```python
def invoke(commands: Commands, name: str, body: Any = None, /, **states: Any = {}) -> Any
```

Call command `name` the way the frontend's `invoke(name, body)` does, without a window.

`body` is JSON-encoded. `states` are the other parameters of the command, e.g. `app_handle=`.
The reply is decoded from JSON when it is JSON, otherwise returned as is.
A rejected command raises `InvokeException`, like in the app.

## run_bundled_app <Badge type="info" text="function" /> {#pytauri_wheel-testing-run_bundled_app}

```python
def run_bundled_app(
    executable: Union[str, Path],
    driver: Union[str, Path],
    package: str,
    *,
    timeout: float = 120,
) -> E2EReport
```

Run a bundled app with an e2e driver script and return its report.

The driver runs inside the app (same contract as `.github/e2e/drive.py`): it drives the UI,
prints one JSON object as its last stdout line, and exits 0 when all checks pass.
The report gets a `returncode` key with the process exit code.
