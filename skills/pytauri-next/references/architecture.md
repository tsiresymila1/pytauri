# Python project architecture (default convention)

Use this layout **whenever the user has not asked for another one**. If the project
already has a structure, follow it instead: never reorganize a user's code unasked.
The goal: a newcomer finds any piece of code from its name, and the business rules can
be tested without a window.

## Pick the size

| The app has | Layout |
|---|---|
| a few commands (≈ up to 6), no storage | **small**: everything in `__init__.py` (the generated template) |
| more commands, a database, several domains | **layered**: the layout below |

Move from small to layered as soon as `__init__.py` mixes commands with business logic
or storage. Keep `main` exported by the package so `[tool.pytauri-next] app =
"my_app:main"` does not change.

## Layered layout

```text
src-python/my_app/
├── __init__.py          # docstring naming the layers + `from my_app.app import main`
├── __main__.py          # `python -m my_app` (from the template, untouched)
├── app.py               # wiring only: run(commands, lifespan=, setup=, background=)
├── registry.py          # `commands = Commands()`: the one registry (next to app.toml)
├── api/                 # pytauri commands, one module per domain
│   ├── __init__.py      # imports every domain module (this registers the commands)
│   ├── invoices.py      # body models (InvoiceIn...) + commands invoice_list, invoice_create
│   └── contacts.py
├── services/            # business rules, plain Python, one module per domain
│   ├── invoices.py
│   └── contacts.py
├── models.py            # storage models (SQLModel / dataclasses); `models/` when large
├── db.py                # engine, session(), init(path); called from setup/lifespan
├── errors.py            # AppError: a rule the user must fix (message shown in the UI)
├── settings.py          # optional: constants, paths derived from app_data_dir
├── tasks.py             # optional: background loops passed to run(background=[...])
├── server.py            # optional: in-app FastAPI/uvicorn (`pytauri-next new --fastapi`)
├── app.toml, capabilities/, icons/   # unchanged
└── frontend/            # built frontend (generated, git-ignored)

tests/
├── conftest.py          # pytest_plugins = ["pytauri_wheel.testing"], `commands` fixture
├── services/test_invoices.py   # business rules, called directly
└── api/test_invoices.py        # commands through invoke(commands, "invoice_create", ...)
```

Create only the files the app needs: no empty `tasks.py` or `settings.py` "for later".

## Dependency rule

```text
app.py ──> api/ ──> services/ ──> models.py, db.py, errors.py
   └──> registry.py <── api/
```

- **`services/` never imports `pytauri_wheel` nor `api/`.** It takes what it needs as
  arguments (a DB session, a path, a client) and raises `AppError`. This keeps the rules
  testable with plain pytest and reusable from a CLI or a server.
- **`api/` is thin**: validate `body` (Pydantic), call one service function, turn the
  result into the response, map `AppError` to `InvokeException(str(e))`. No SQL, no
  business rule in a command.
- **Only `app.py` calls `run()`**; only `registry.py` creates `Commands()`.
- `models.py` and `errors.py` import nothing from the app except each other.

## Code patterns

```python
# registry.py
from pytauri_wheel import Commands

commands = Commands()  # in the package root: finds app.toml next to this file
```

`Commands()` reads `app.toml` from the directory of the module that creates it. Created
inside `api/`, it would look in `api/`: then pass the directory,
`Commands(Path(__file__).resolve().parent.parent)`. Creating it in `registry.py` avoids that.

```python
# api/__init__.py
"""The pytauri commands, one module per domain. Importing them registers the commands."""

from my_app.api import contacts, invoices
from my_app.registry import commands

__all__ = ["commands", "contacts", "invoices"]
```

A domain module not imported here registers nothing: its commands are missing at
runtime and from the generated TypeScript client.

```python
# api/invoices.py
"""Invoices: list and create."""

from pydantic import BaseModel
from pytauri_wheel import InvokeException

from my_app import db
from my_app.errors import AppError
from my_app.registry import commands
from my_app.services import invoices as service


class InvoiceIn(BaseModel):
    contact_id: int
    amount_cents: int


class InvoiceOut(BaseModel):
    id: int
    number: str


@commands.command()
def invoice_create(body: InvoiceIn) -> InvoiceOut:   # plain def: DB work runs in a thread
    try:
        with db.session() as s:
            inv = service.create(s, body.contact_id, body.amount_cents)
            return InvoiceOut(id=inv.id, number=inv.number)
    except AppError as e:
        raise InvokeException(str(e)) from None
```

```python
# services/invoices.py
"""Invoices: numbering and the rules of creation."""

from sqlmodel import Session

from my_app.errors import AppError
from my_app.models import Invoice


def create(s: Session, contact_id: int, amount_cents: int) -> Invoice:
    if amount_cents <= 0:
        raise AppError("the amount must be positive")
    ...
```

```python
# app.py
"""Wiring: the commands, the database at startup, the windows."""

from pathlib import Path

from pytauri_wheel import AppHandle, Manager, run

from my_app import db
from my_app.api import commands


def setup(app_handle: AppHandle) -> None:
    data_dir = Path(Manager.path(app_handle).app_data_dir())
    data_dir.mkdir(parents=True, exist_ok=True)
    db.init(data_dir / "my_app.sqlite")


def main() -> int:
    return run(commands, setup=setup)
```

## Naming

- Commands: `snake_case`, **domain first, then verb**: `invoice_list`, `invoice_create`,
  `contact_delete`. They become `api.invoiceList()`... in the client and group by domain.
- Body models: `<Thing>In`; response models: `<Thing>Out` (or the storage model when it
  is safe to expose). Declared in the `api/` module of their command.
- One domain = the same name in `api/`, `services/` and `tests/`: `invoices.py` everywhere.
- Money in integer cents, dates as ISO strings (`YYYY-MM-DD`) at the API boundary.
- Every module starts with a one-line docstring saying what it holds.

## Size and readability

- **One file, one job, about 150 lines** (200 at most). Longer: split by responsibility,
  not into `part2`. A file whose summary needs "and" twice is two files.
- One function, one level of detail, about 30 lines. Extract a step when it has a name.
- Names say what (`target_speed`), comments say why. Constants to tune go at the top of
  the file, named, with their unit.
- Split when the code gets there, not before: no empty folders, no one-line wrappers.

## Frontend

Same idea: `main.ts` only wires things together, and what computes never touches the page.

```text
src/
├── main.ts        # entry point: creates the parts, connects them
├── client/        # GENERATED, never edited
├── <domain>/      # logic of a domain, no DOM: can be tested and reused
├── ui/            # reads and writes the page
└── views/         # one file per screen, in a React / Vue / Svelte app
```

`examples/ridge-run` is a full example: `sim/` (physics) knows nothing of `scene/` (3D),
`game/` ties them together, `ui/` holds the menu and the HUD.

## Where does it go?

| Code | File |
|---|---|
| a rule ("an invoice cannot be edited once sent") | `services/<domain>.py` |
| a new command for the UI | `api/<domain>.py`, then imported in `api/__init__.py` |
| a table / column | `models.py` (+ migration or seed in `db.py`) |
| a message the user must read | `raise AppError(...)` in the service |
| open/close a resource for the whole run | `lifespan=` in `app.py` (or `setup=`) |
| a periodic job, a watcher | `tasks.py`, passed to `run(background=[...])` |
| tray, menus, window events | a `setup` function in `app.py` (or `tray.py` when long) |
| PDF, export, parsing helpers | `services/<what>.py` (e.g. `services/pdf.py`) |

`examples/accounting` in the repository follows this convention (with `api/common.py`
instead of `registry.py`).
