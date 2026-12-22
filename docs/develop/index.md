# Develop

Everything you need while building your app:

- [Calling Python from the frontend](calling-python.md): commands, arguments, errors.
- [Calling the frontend from Python](calling-frontend.md): channels and events.
- [State management](state.md): share objects between commands.
- [Configuration](configuration.md): `app.toml`, capabilities and `[tool.pytauri-next]`.
- [Built-in plugins](plugins.md): dialog, notification, fs, shell, http... enabled from `app.toml`.
- [Python plugins](python-plugins.md), the [Store](store.md) and the [SQL plugin](sql.md).
- [TypeScript client](typescript.md): typed functions generated from your commands, updated on every reload.
- [Debugging](debugging.md): breakpoints in your commands with `dev --debug`.

## The dev loop

```bash
uv run pytauri-next dev
```

| You change | What happens |
|---|---|
| frontend files | Vite HMR updates the page, the app keeps running |
| a `.py` file | changed modules are reloaded **in the running app**, `Commands` get the new handlers |
| `app.toml` / `capabilities/` | the app restarts |
| `main()` (windows, plugins, setup) | use `pytauri-next dev --cold`: restart on every `.py` change |

If a reload fails (e.g. a syntax error), the previous code keeps running and the error
is printed. Fix it and save again.

### Options

```bash
uv run pytauri-next dev -c '{"app": {"windows": [{"title": "Debug"}]}}' -- --verbose
```

- `-c/--config`: JSON (or a `.json` / `.toml` file) merged into `app.toml` for this run;
  repeatable.
- `--no-watch`: no reload at all; `--no-dev-server-wait`: do not wait for `devUrl`.
- Arguments after `--` are passed to your app (`sys.argv[1:]`).
