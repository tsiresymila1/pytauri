"""Showcase: a notes app that uses the main features of pytauri-next.

- commands with typed bodies and results (and a generated TypeScript client);
- the SQL plugin (notes in SQLite) and the Store plugin (settings in JSON);
- built-in plugins from `app.toml`: dialog (save file) and notification;
- a background task pushing events to the frontend.
"""

import sqlite3
from datetime import datetime
from pathlib import Path

from anyio import sleep, to_thread
from anyio.from_thread import start_blocking_portal
from pydantic import BaseModel, Field
from pytauri import AppHandle, Commands, Emitter
from pytauri.ipc import InvokeException
from pytauri_utils.sql import Sql
from pytauri_utils.store import Store
from pytauri_wheel.lib import builder_factory, context_factory, plugins

# the directory of `app.toml`, `capabilities/`, `icons/` and the built `frontend/`
APP_DIR = Path(__file__).parent.absolute()
DB = "sqlite:notes.db"
"""In the app data directory, e.g. `~/Library/Application Support/<identifier>/`."""

# `experimental_gen_ts`: records the types for the TypeScript client (`pytauri-next gen-ts`)
commands = Commands(experimental_gen_ts=True)
sql = Sql()
sql.install(commands)  # `sql:*` commands, also usable from the frontend
store = Store()
store.install(commands)  # `store:*` commands: the frontend keeps its settings there


# --- notes (SQLite through the SQL plugin) -----------------------------------


class NewNote(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    body: str = ""


class Note(NewNote):
    id: int
    created: str


def _db(
    app_handle: AppHandle, query: str, values: tuple[object, ...] = ()
) -> list[sqlite3.Row]:
    with sql.connection(app_handle, DB) as conn:
        conn.execute(
            "CREATE TABLE IF NOT EXISTS notes ("
            "id INTEGER PRIMARY KEY, title TEXT NOT NULL, body TEXT NOT NULL, created TEXT NOT NULL)"
        )
        return conn.execute(query, values).fetchall()


@commands.command()
async def list_notes(app_handle: AppHandle) -> list[Note]:
    """All notes, newest first."""
    rows = await to_thread.run_sync(
        _db, app_handle, "SELECT * FROM notes ORDER BY id DESC"
    )
    return [Note(**dict(row)) for row in rows]


@commands.command()
async def add_note(body: NewNote, app_handle: AppHandle) -> Note:
    """Save a note and return it."""
    created = datetime.now().isoformat(timespec="seconds")
    (row,) = await to_thread.run_sync(
        _db,
        app_handle,
        "INSERT INTO notes (title, body, created) VALUES (?, ?, ?) RETURNING *",
        (body.title, body.body, created),
    )
    return Note(**dict(row))


@commands.command()
async def delete_note(body: int, app_handle: AppHandle) -> bool:
    """Delete a note by id; `false` if there was none."""
    rows = await to_thread.run_sync(
        _db, app_handle, "DELETE FROM notes WHERE id = ? RETURNING id", (body,)
    )
    return bool(rows)


class Export(BaseModel):
    path: str
    """Chosen by the user in the save dialog (frontend)."""


@commands.command()
async def export_notes(body: Export, app_handle: AppHandle) -> int:
    """Write all notes as Markdown to `path`; returns how many."""
    notes = await list_notes(app_handle)
    path = Path(body.path)
    if path.suffix.lower() not in (".md", ".txt"):
        raise InvokeException("export to a .md or .txt file")
    text = "\n".join(f"## {n.title}\n\n_{n.created}_\n\n{n.body}\n" for n in notes)
    await to_thread.run_sync(path.write_text, text, "utf-8")
    return len(notes)


# --- Python -> frontend: events from a background task -----------------------


class Stats(BaseModel):
    notes: int
    time: str


async def stats(app_handle: AppHandle) -> None:
    """Background task: emits a `stats` event every 2 seconds (`listen("stats", ...)`)."""
    while True:
        (row,) = await to_thread.run_sync(
            _db, app_handle, "SELECT count(*) AS n FROM notes"
        )
        Emitter.emit(
            app_handle,
            "stats",
            Stats(notes=row["n"], time=datetime.now().strftime("%H:%M:%S")),
        )
        await sleep(2)


def main() -> int:
    """Run the app."""
    # commands and background tasks run on this asyncio event loop (in its own thread)
    with start_blocking_portal("asyncio") as portal:
        app = builder_factory().build(
            context=context_factory(APP_DIR),
            invoke_handler=commands.generate_handler(portal),
            plugins=plugins(APP_DIR),  # the `[plugins.*]` of `app.toml`
        )
        background = portal.start_task_soon(stats, app.handle())
        try:
            return app.run_return()
        finally:
            background.cancel()
