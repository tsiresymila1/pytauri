# CLI: `pytauri-next`

Installed in the project's `dev` group (`uv run pytauri-next ...`); outside a project use
`uvx pytauri-next-cli ...`. Every command but `new`/`init` works from anywhere inside the
project (it finds the `pyproject.toml` with `[tool.pytauri-next]`).

| Command | Synopsis | Notes |
|---|---|---|
| `new` | `new [NAME] [DIR] [-t TEMPLATE] [-m npm\|pnpm\|yarn\|bun] [--identifier ID] [--fastapi\|--no-fastapi] [--mobile] [-y] [-f]` | templates `vanilla react vue svelte solid preact` (+`-ts`, default `vanilla-ts`). Asks for missing values unless `-y`. Needs Node. Name: lowercase, digits, `-`, not a stdlib module name. |
| `init` | `init [-A NAME] [-W TITLE] [-D DIST] [-P DEV_URL] [--before-dev-command C] [--before-build-command C] [--identifier ID] [--ci] [-f] [-d DIR]` | add the Python app to an existing frontend; defaults `dist`, `http://localhost:5173`, `<manager> run dev/build`. `--ci` = no questions. |
| `dev` | `dev [-c CONFIG]... [--cold] [--no-watch] [--no-dev-server-wait] [--debug [PORT]] [-- ARGS]` | hot reload of `.py`; restart on `app.toml`/capabilities; `-c` merges JSON/TOML into `app.toml` for the run. Closing the window ends it. |
| `build` | `build [-b BUNDLES] [--no-bundle] [--smoke DRIVER]` | beforeBuildCommand → gen-ts first → `target/wheels/` → `target/bundle/`; `--smoke` runs an e2e driver in the macOS `.app`, fails if a check fails |
| `bundle` | `bundle [-b BUNDLES]` | bundles from the last wheel |
| `add` / `remove` | `add PLUGIN` | edits `[plugins.PLUGIN]` in `app.toml` |
| `info` | `info` | versions, missing build tools (with install commands), config summary |
| `gen-ts` | `gen-ts` | writes `ts-client` (`apiClient.ts`, `_apiTypes.d.ts`, and `events.ts` for `@commands.event`); uses the frontend's `json-schema-to-typescript`, else npx |
| `inspect` | `inspect` | app config as the app reads it + each capability (windows, permissions) |
| `capability` | `capability list` / `capability new ID --window LABEL [--permission P]... [--description D] [--force]` | capability files in `capabilities/` |
| `permission` | `permission grant CAP PERM` / `permission revoke CAP PERM` | e.g. `permission grant default dialog:default` |
| `plugin new` | `plugin new NAME [--directory DIR] [--android] [--force]` | Python plugin project `pytauri-NAME/` (entry point, test, README) |
| `test` | `test [PYTEST_ARGS]...` | pytest in the project env (`uv run --with pytest`); see python-api.md "Testing" |
| `android` | `android dev [--device SERIAL]` / `android run [--release] [--no-logs]` / `android build [--apk] [--target aarch64\|x86_64]` / `android keystore [PATH]` / `android wheel NAME==VERSION` | experimental; needs the Android SDK and Java 17 (no Rust, no NDK). Creates `src-android/`. Signing from `PYTAURI_ANDROID_*` env vars. Read <https://pytauri-next.vercel.app/guide/android> first |
| `completions` | `completions bash\|zsh\|fish` | shell completion script |
| `icon` | `icon [IMAGE] [-o DIR]` | default input `app-icon.png`, output the app's `icons/` |
| `signer` | `signer generate [-w FILE] [-p PASS] [-f] [--ci]` / `signer sign FILE [-k KEY] [-p PASS]` | update signing keys (distribute.md) |

Exit codes: `0` ok, `1` CLI error (`error: ...` on stderr), `130` interrupted, else the
failing frontend/build command's code.

Non-interactive use (agents, CI): always pass `-y` to `new`, `--ci` to `init` and
`signer generate`, otherwise the command waits for answers. `dev` runs until the window
closes: start it for the user, or in the background, rather than waiting on it.

## `dev`: state across hot reloads

Only the changed statements of a module run again, and what depends on them, also in the modules that
import them: other globals keep their value. Running coroutines keep their old code, but the tasks of
`run(background=[...])`, which restart. `r` + Enter on its standard input restarts the app (needed for
`main()`, `setup`, `lifespan`), `q` stops it. A module can define `__hot_reload__(previous: dict)` to close
what was replaced. A busy `devUrl` port is replaced by the next free one. After `uv add`, the app restarts
by itself (on Android too, without building the APK). `dev` warns when a newer CLI or wheel is on
PyPI (once a day; off with `PYTAURI_NEXT_NO_UPDATE_CHECK=1`).
