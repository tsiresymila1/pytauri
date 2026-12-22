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
pytauri-next new [NAME] [DIRECTORY] [-m MANAGER] [-t TEMPLATE] [--identifier ID] [-y] [-f]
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
| `.py` file | hot reload: changed modules are re-imported in the running app and `Commands` get the new handlers |
| `app.toml`, `capabilities/` | app restart |
| frontend | handled by the dev server (HMR) |

| Option | |
|---|---|
| `-c`, `--config` | JSON, or a `.json` / `.toml` file, merged into `app.toml` for this run (repeatable) |
| `--cold` | restart the app on every `.py` change, e.g. when editing `main()` |
| `--no-watch` | do not watch files |
| `--no-dev-server-wait` | do not wait for `devUrl` |
| `--debug [PORT]` | let a debugger attach (debugpy, port 5678); see [Debugging](../develop/debugging.md) |
| `-- ARGS` | arguments for the app (`sys.argv[1:]`) |

`Ctrl+C` stops the app and the dev server. Closing the app window stops `dev` too.

## `build`

```text
pytauri-next build [-b BUNDLES] [--no-bundle]
```

1. runs `build.beforeBuildCommand`;
2. copies `frontend-dist` into the package, if set;
3. builds the sdist and wheel into `target/wheels/` with `uv build` (or `python -m build`);
4. makes the bundles of the current OS into `target/bundle/`.

| Option | |
|---|---|
| `-b`, `--bundles` | comma separated, default all: `app,dmg` (macOS), `deb,appimage,rpm` (Linux; `rpm` with rpmbuild), `app,nsis,msi` (Windows; `msi` with WiX) |
| `--no-bundle` | stop after the wheel |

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
[Built-in plugins](../develop/plugins.md) for the list.

## `info`

```text
pytauri-next info
```

Prints the OS, Python, uv, Node.js and package manager versions, the installed
`pytauri-next*` packages and, in a project, a summary of `app.toml`.

It also checks the build tools of this OS (`✔` found, `✘` missing, with the command to
install it): the Linux WebKitGTK library, WebView2 and WiX on Windows, `codesign` on macOS...
Run it first when `dev` or `build` fails.

## `gen-ts`

```text
pytauri-next gen-ts
```

Writes the typed TypeScript client of the commands (`apiClient.ts`, `_apiTypes.d.ts`)
into `ts-client`. `dev` runs it at start and after every hot reload, `build` before
`beforeBuildCommand`. See [TypeScript client](../develop/typescript.md).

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
