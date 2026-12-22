# pytauri-next-cli

Command line for [pytauri-next](https://github.com/tsiresymila1/pytauri) apps built with
`pytauri-next-wheel`: Python + a frontend, **no Rust toolchain needed**.

```bash
pip install pytauri-next-cli
pytauri-next new my-app   # Python + Vite + TypeScript project
cd my-app && npm install && uv sync
uv run pytauri-next dev   # frontend dev server + app, with hot reload
uv run pytauri-next build # beforeBuildCommand, then sdist + wheel
```

## Configuration

The Tauri config (`Tauri.toml` / `tauri.conf.json`) stays the single source of truth,
exactly like with `tauri dev` / `tauri build`:

```toml
# Tauri.toml
[build]
frontendDist = "./frontend"
devUrl = "http://localhost:1420"
beforeDevCommand = "pnpm dev"
beforeBuildCommand = "pnpm build"
```

Python-specific settings go in `pyproject.toml`:

```toml
[tool.pytauri-next]
app = "my_app:main"        # required: entry point, `module:function`
tauri-dir = "src/my_app"   # optional: found automatically
frontend-dir = ".."        # optional: defaults to the nearest `package.json`
```

## `pytauri-next dev`

- runs `beforeDevCommand`, waits for `devUrl`, then starts the app with
  `frontendDist` pointed to `devUrl` (no code needed in your app);
- **frontend**: changes are applied by the dev server (Vite HMR), the app keeps running;
- **Python**: on save, the changed modules are reloaded in the running app and its
  `Commands` get the new handlers: windows and frontend state are kept.
  If the reload fails, the previous code keeps running and the error is printed;
- **Tauri config / `capabilities/`**: the app is restarted;
- `--cold`: restart the app on every `.py` change instead (needed when you change
  `main()` itself, e.g. the plugins or windows it creates).
