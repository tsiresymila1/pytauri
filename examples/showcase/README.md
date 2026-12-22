<p align="center"><img src="https://pytauri-next.vercel.app/assets/logo.svg" width="96" alt="PyTauri Next logo"></p>

# Showcase

📖 Documentation: <https://pytauri-next.vercel.app/>

A notes app that uses the main features of
[pytauri-next](https://github.com/tsiresymila1/pytauri), in Python + React, with **no
Rust toolchain**:

| Feature | Where |
|---|---|
| Typed commands (`list_notes`, `add_note`, `delete_note`, `export_notes`) | `src-python/showcase/__init__.py` |
| Generated TypeScript client (`api.addNote(...)`) | `src/client/`, used in `src/App.tsx` |
| SQLite through the SQL plugin (`sql.connection`) | the notes |
| JSON settings through the Store plugin (`api.storeGet/storeSet`) | the theme |
| Built-in plugins enabled in `app.toml`: `dialog`, `notification` | *Export…* |
| A background task emitting events | the `stats` line |
| Validation errors returned to the frontend | add a note without a title |

```bash
npm install
uv sync
uv run pytauri-next dev     # hot reload; the TypeScript client follows the commands
uv run pytauri-next build   # .app/.dmg, .deb/AppImage or setup.exe
```
