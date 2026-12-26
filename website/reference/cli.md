# CLI Reference

```bash
uvx pytauri-next-cli new      # create a project; afterwards it is in the project's `dev` group
pytauri-next <command> [options]
pytauri-next --version
```

Every command except `new` and `init` runs from the project directory, or any directory
below it: the CLI looks up the nearest `pyproject.toml` with a `[tool.pytauri-next]`
section.

| Command | |
|---|---|
| [`new`](#new) | create a project |
| [`init`](#init) | add the Python app to an existing frontend project |
| [`dev`](#dev) | run the app with hot reload |
| [`build`](#build) | frontend, wheel, then the installable app |
| [`bundle`](#bundle) | the installable app, from the last built wheel |
| [`add` / `remove`](#add-remove) | enable or disable a built-in plugin |
| [`info`](#info) | environment, build tools, packages and app config |
| [`signer`](#signer) | update signing keys and signatures |
| [`gen-ts`](#gen-ts) | the typed TypeScript client of the commands |
| [`icon`](#icon) | generate the app icons |

## `new`

```text
pytauri-next new [NAME] [DIRECTORY] [-m MANAGER] [-t TEMPLATE] [--identifier ID] [--fastapi | --no-fastapi] [--mobile] [-y] [-f]
```

Creates a project: a [create-vite](https://vite.dev/guide/#scaffolding-your-first-vite-project)
frontend, then the Python app in `src-python/<package>/`. In a terminal, it asks for
everything not given as an option.

| Option | Default | |
|---|---|---|
| `NAME` | `pytauri-app` | lowercase letters, digits and `-`, not a standard library module |
| `DIRECTORY` | `./NAME` | target directory |
| `-m`, `--manager` | the one running the command, else `npm` | `npm`, `pnpm`, `yarn`, `bun` |
| `-t`, `--template` | `vanilla-ts` | `vanilla`, `react`, `vue`, `svelte`, `solid`, `preact`; add `-ts` for TypeScript |
| `--identifier` | `com.NAME.app` | reverse domain name |
| `--fastapi`, `--no-fastapi` | asked | add a FastAPI server inside the app |
| `--mobile` | | an Android app (experimental): a Rust `src-tauri/`, Python on `pytauri` only |
| `-y`, `--yes` | | do not ask, use the defaults |
| `-f`, `--force` | | overwrite a non-empty directory |

Adds the `pytauri-next` npm package to `package.json`, and
`target/` and the built frontend to `.gitignore`. Yarn projects get
`nodeLinker: node-modules`.

## `init`

```text
pytauri-next init [-A NAME] [-W TITLE] [-D DIST] [-P URL] [--before-dev-command CMD]
                  [--before-build-command CMD] [--identifier ID] [--ci] [-f] [-d DIR]
```

Adds the Python app (`src-python/<package>/`, `pyproject.toml`) to the frontend project
in the current directory (or `-d DIR`). In a terminal, it asks for everything not given.

| Option | Default | |
|---|---|---|
| `-A`, `--app-name` | `package.json` name | app name |
| `-W`, `--window-title` | app name | window title |
| `-D`, `--frontend-dist` | `dist` | built web assets, relative to the project; copied into the package by `build` |
| `-P`, `--dev-url` | `http://localhost:5173` | dev server URL |
| `--before-dev-command` | `<manager> run dev` | frontend dev command |
| `--before-build-command` | `<manager> run build` | frontend build command |
| `--identifier` | `com.NAME.app` | reverse domain name |
| `--ci` | | do not ask, use the defaults |
| `-f`, `--force` | | overwrite `pyproject.toml` |

The package manager is detected from the lockfile.

## `dev`

```text
pytauri-next dev [-c CONFIG]... [--cold] [--no-watch] [--no-dev-server-wait] [-- ARGS...]
```

1. runs `build.beforeDevCommand` (in `frontend-dir`);
2. waits until `build.devUrl` responds;
3. starts the app (`[tool.pytauri-next] app`) with its frontend pointed to `devUrl`;
4. watches the project:

| Change | Effect |
|---|---|
| `.py` file | [hot reload](#hot-reload): what changed runs again in the running app, in under a second |
| `app.toml`, `capabilities/` | app restart |
| `uv add`, `uv remove` | app restart, once the packages are installed |
| frontend | handled by the dev server (HMR) |

| Key | |
|---|---|
| `r` | restart the app, with an empty state |
| `q`, `Ctrl+C` | stop the app and the dev server |
| `h` | help |

An error covers the app with a red screen, until it is fixed: a failed reload, an uncaught error in a command,
in a background task or in the page. A file with a syntax error is not sent, and the app goes on with the previous
code. If the app crashes, saving a file starts it again.

| Option | |
|---|---|
| `-c`, `--config` | JSON, or a `.json` / `.toml` file, merged into `app.toml` for this run (repeatable) |
| `--cold` | restart the app on every `.py` change, e.g. when editing `main()` |
| `--no-watch` | do not watch files |
| `--no-dev-server-wait` | do not wait for `devUrl` |
| `--debug [PORT]` | let a debugger attach (debugpy, port 5678); see [Debugging](../guide/debugging.md) |
| `-- ARGS` | arguments for the app (`sys.argv[1:]`) |

Closing the app window stops `dev` too.

If another program uses the port of `devUrl`, the next free one is taken, for `devUrl` and in
`beforeDevCommand`: several projects can run at the same time. A dev server of this project that a killed
`dev` left behind is stopped first (macOS and Linux).

### Hot reload

Only the statements that changed run again, and those that use them at module level: the other names of
the module keep their value (a connection, a cache). The modules that import what changed get it too, and
commands that use a changed model are registered again. If the new code fails, nothing changes.

What is running ends with its old code. The tasks of `run(background=[...])` start again with the new
one; for `main()`, `setup` and `lifespan`, press `r`.

To close what a reload replaces, define `__hot_reload__`, called after it with the globals as they were:

```python
engine = create_engine(URL)


def __hot_reload__(previous: dict) -> None:
    if previous["engine"] is not engine:  # the line above changed
        previous["engine"].dispose()
```

`dev` also says when a newer `pytauri-next-cli` or `pytauri-next-wheel` is out, with the
command to upgrade. It asks PyPI at most once a day; turn it off with
`PYTAURI_NEXT_NO_UPDATE_CHECK=1` (it is off in CI).

On macOS the app runs from a generated development `.app`, so the Dock shows the app's name
and icon, also with a free-threaded Python. This needs an up-to-date `pytauri-next-cli` in
the project's environment (`uv sync --upgrade-package pytauri-next-cli`).

## `build`

```text
pytauri-next build [-b BUNDLES] [--no-bundle] [--smoke DRIVER]
```

1. runs `build.beforeBuildCommand`;
2. copies `frontend-dist` into the package, if set;
3. builds the sdist and wheel into `target/wheels/` with `uv build` (or `python -m build`);
4. makes the bundles of the current OS into `target/bundle/`.

| Option | |
|---|---|
| `-b`, `--bundles` | comma separated, default all: `app,dmg` (macOS), `deb,appimage,rpm` (Linux; `rpm` with rpmbuild), `app,nsis,msi` (Windows; `msi` with WiX) |
| `--no-bundle` | stop after the wheel |
| `--smoke DRIVER` | run this e2e driver in the bundled `.app` (macOS) and fail if a check fails; see [Testing](../guide/testing.md#test-the-bundled-app) |

See [Distribute](../distribute/index.md).

## `bundle`

```text
pytauri-next bundle [-b BUNDLES]
```

Makes the bundles from the last wheel in `target/wheels/`, without building again.

## `add` / `remove` { #add-remove }

```text
pytauri-next add PLUGIN
pytauri-next remove PLUGIN
```

Adds (or removes) the `[plugins.PLUGIN]` table of `app.toml`. Projects without the
`pytauri-next` npm package get the plugin's JavaScript API installed (or removed). See
[Built-in plugins](../guide/plugins.md) for the list.

## `info`

```text
pytauri-next info
```

Prints the OS, Python, uv, Node.js and package manager versions, the installed
`pytauri-next*` packages and, in a project, a summary of `app.toml`.

It also checks the build tools of this OS (`✔` found, `✘` missing, with the command to
install it): the Linux WebKitGTK library, WebView2 and WiX on Windows, `codesign` on macOS...
Run it first when `dev` or `build` fails.

## `inspect`

```text
pytauri-next inspect
```

Prints the app config the way the app reads it (product, windows, plugins) and each
capability: its windows and permissions.

## `capability` / `permission` { #capability-permission }

```text
pytauri-next capability list
pytauri-next capability new IDENTIFIER --window LABEL [--permission PERMISSION]... [--description TEXT] [--force]
pytauri-next permission grant CAPABILITY PERMISSION
pytauri-next permission revoke CAPABILITY PERMISSION
```

A capability (a file in `capabilities/`) gives windows permissions: `core:default`,
`dialog:default`, `fs:allow-read-text-file`... `--window` and `--permission` can be
repeated. A window must be listed in a capability to call Python; see
[Multiple Windows](../guide/multi-window.md#let-the-new-window-call-python).

## `plugin new`

```text
pytauri-next plugin new NAME [--directory DIR] [--mobile] [--force]
```

Creates a Python plugin project (default `pytauri-NAME/`): a package with a
`pytauri_next.plugins` entry point. An app that installs it enables it with
`[plugins.NAME]` in `app.toml`. `--mobile` adds a side in Kotlin and one in Swift. See [Write a Plugin](../guide/write-a-plugin.md).

## `test`

```text
pytauri-next test [PYTEST_ARGS]...
```

Runs the app's pytest suite in the project's environment (`uv run --with pytest`); the
arguments go to pytest. See [Testing](../guide/testing.md).

## `go` (experimental)

```text
pytauri-next go [--usb] [--device SERIAL] [--host ADDRESS] [--cold] [--wheels DIR]
```

Runs the app on an Android phone that has PyTauri Go ([guide](../guide/android-go.md)): scan the QR
code, on the same Wi-Fi. No Android SDK, no build; the changes appear as you save. `--usb`
goes through the cable and `adb` instead. An app with its own Kotlin code needs `android dev`.

## `android` (experimental) { #android }

```text
pytauri-next android dev      [--device SERIAL] [--cold] [--rebuild] [--wheels DIR]
pytauri-next android run      [--device SERIAL] [--release] [--no-logs] [--wheels DIR]
pytauri-next android build    [--apk] [--debug] [--target {aarch64,x86_64}] [--wheels DIR]
pytauri-next android init
pytauri-next android keystore [PATH]
pytauri-next android wheel    NAME==VERSION [--target {aarch64,x86_64}] [--out DIR]
```

See the [Android guide](../guide/android.md). With several devices, choose one with `--device`, or with
`ANDROID_SERIAL` like `adb`. `dev` runs the app on a device with hot reload; `run`
installs and starts an APK, and follows its logs; `build` makes the release, signed with the key
that `keystore` made in `~/.pytauri-next`, or with the one of `PYTAURI_ANDROID_KEYSTORE`, `PYTAURI_ANDROID_KEYSTORE_PASSWORD`, `PYTAURI_ANDROID_KEY_ALIAS` and
`PYTAURI_ANDROID_KEY_PASSWORD`. No command needs Rust, but to build a package from its source. `init` only writes the project (`src-android/`), which the others
do too. `keystore` creates a signing key; `wheel` builds the Android wheel of a package.

A project with Rust (`new --mobile`) only has `init` and `build --python-root DIR [--apk]`, where `DIR` is a
cross-compiled CPython (see `scripts/android/build-python.sh`).

## `ios` (new) { #ios }

```sh
pytauri-next ios dev     [--device NAME] [--cold] [--rebuild] [--wheels DIR]
pytauri-next ios run     [--device NAME] [--release] [--no-logs] [--wheels DIR]
pytauri-next ios build   [--method {app-store-connect,release-testing,debugging}] [--simulator] [--wheels DIR]
pytauri-next ios init
```

On a Mac with Xcode 16 or later. See the [iPhone guide](../guide/ios.md). `--device` is the name or the UDID of a
simulator, an iPhone or an iPad; by default, the simulator that is open, else the most recent iPhone. `build` makes the
signed `.ipa`; `--simulator`, a release `App.app` for the simulators, without signing. The team that signs is `team` in
`[tool.pytauri-next.ios]`, or `PYTAURI_IOS_TEAM`. `init` only writes the project (`src-ios/`), which the others do too.

## `completions`

```text
pytauri-next completions {bash,zsh,fish}
```

Prints the shell completion script, e.g. `pytauri-next completions zsh > ~/.zfunc/_pytauri-next`.

## `gen-ts`

```text
pytauri-next gen-ts
```

Writes the typed TypeScript client of the commands (`apiClient.ts`, `_apiTypes.d.ts`)
into `ts-client`, and of the events declared with `@commands.event(name)` (`events.ts`,
`_eventTypes.d.ts`). `dev` runs it at start and after every hot reload, `build` before
`beforeBuildCommand`. See [TypeScript client](../guide/typescript.md).

## `signer`

```text
pytauri-next signer generate [-w KEY_FILE] [-p PASSWORD] [-f] [--ci]
pytauri-next signer sign FILE [-k KEY] [-p PASSWORD]
```

`generate` creates the key pair that signs updates (default
`~/.pytauri-next/<project>.key` and `.key.pub`); it asks for a password unless `-p` or
`--ci` is given. `sign` signs a file into `FILE.sig`, with `-k` or
`PYTAURI_NEXT_SIGNING_PRIVATE_KEY`. See [Updates](../distribute/updates.md).

## `icon`

```text
pytauri-next icon [IMAGE] [-o DIR]
```

Generates `32x32.png`, `128x128.png`, `128x128@2x.png`, `icon.png`, `icon.ico` and
`icon.icns` from a square image (default `app-icon.png`, 1024x1024 recommended) into the
app's `icons/` (or `-o DIR`).

## Exit codes

`0` on success, `1` on a CLI error (printed as `error: ...`), `130` when interrupted,
otherwise the exit code of the failing frontend or build command.

