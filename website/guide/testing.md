# Testing

## Test the commands, without a window

`pytauri_wheel.testing` calls a command the way the frontend's `pyInvoke` does: the body
is sent as JSON and the reply is decoded. No window, no app: plain pytest.

```python
# tests/conftest.py
import pytest
from my_app import commands as app_commands

pytest_plugins = ["pytauri_wheel.testing"]  # the `app_handle` fixture


@pytest.fixture
def commands():
    return app_commands
```

```python
# tests/test_commands.py
import pytest
from pytauri.ipc import InvokeException
from pytauri_wheel.testing import invoke


def test_greet(commands):
    assert invoke(commands, "greet", {"name": "Ada"}) == "Hello, Ada!"


def test_greet_rejected(commands):
    with pytest.raises(InvokeException):  # the command rejected the call
        invoke(commands, "greet", {"name": ""})


def test_version(commands, app_handle):
    # the other parameters of a command are passed by name
    assert invoke(commands, "version", app_handle=app_handle) == "1.0"
```

`app_handle` is a stand-in that does nothing: a command that really uses the app (windows,
events) is tested in the bundled app, below.

Run the tests:

```bash
uv run pytauri-next test        # pytest, added for this run only
uv run pytauri-next test -k greet -x   # pytest's own options
```

## Test the bundled app

A driver script runs inside the bundled app, with its Python: it drives the UI, then
prints its checks as one JSON object on its last line and exits 0 when all pass.

```json
{"greet": true, "channel": true, "startup_s": 1.3}
```

The boolean values are the checks; other values are kept as information.
[`.github/e2e/drive.py`](https://github.com/tsiresymila1/pytauri/blob/main/.github/e2e/drive.py)
is a complete driver for the app of `pytauri-next new`.

**After a build** (macOS `.app`): the build fails when a check fails.

```bash
uv run pytauri-next build --smoke tests/drive.py
```

**From pytest**, on any OS, with the `e2e_run` fixture:

```python
def test_bundled_app(e2e_run):
    report = e2e_run(package="my_app")  # skipped unless the env vars below are set
    assert report["returncode"] == 0
    assert report["greet"]
```

```bash
PYTAURI_E2E_APP=path/to/the/app/executable PYTAURI_E2E_DRIVER=tests/drive.py \
  uv run pytauri-next test
```
