# Configuration

Two files, two jobs:

| File | Owns |
|---|---|
| `src-python/<pkg>/app.toml` | the app: name, version, identifier, windows, security, frontend build, plugins, bundle. Ships inside the package, so built apps read it too. |
| `pyproject.toml` | the Python project (dependencies, entry point) and CLI settings in `[tool.pytauri-next]` |

`app.toml` uses the Tauri 2 config schema (<https://v2.tauri.app/reference/config/>) in
TOML, plus `[plugins.<name>]` tables. Older projects with `Tauri.toml`/`tauri.conf.json`
keep working; new work goes in `app.toml`.

## app.toml

```toml
productName = "My App"                 # window/bundle name
version = "0.1.0"                      # app version; updater compares it
identifier = "com.example.my-app"      # reverse-DNS, unique; data dirs are named after it
shortDescription = "Does things"       # .deb description

[build]
frontendDist = "./frontend"            # built frontend, relative to app.toml
devUrl = "http://localhost:1420"       # loaded by `dev`
beforeDevCommand = "npm run dev -- --port 1420 --strictPort"
beforeBuildCommand = "npm run build -- --outDir src-python/my_app/frontend --emptyOutDir"

[[app.windows]]
label = "main"                         # default "main"; capabilities refer to it
title = "My App"
width = 1000
height = 700
minWidth = 600
minHeight = 400
center = true
# resizable, fullscreen, maximized, decorations, transparent, alwaysOnTop...

[app.security]
csp = "default-src 'self'; img-src 'self' data:"   # null disables CSP
# capabilities = ["default"]           # default: every file in capabilities/

[bundle]
icon = ["icons/icon.png", "icons/icon.ico", "icons/icon.icns"]
createUpdaterArtifacts = true          # only with the updater (distribute.md)
[bundle.macOS]
minimumSystemVersion = "11.0"

[plugins.opener]                       # enabled plugins (plugins.md)
[plugins.store]
```

- The dev server port in `devUrl` and in `beforeDevCommand` must match.
- `beforeBuildCommand` must write the build into `frontendDist` (inside the package), so
  the wheel ships it. With `init`, `frontend-dist` in `pyproject.toml` copies it instead.
- Commands accept a string or `{ script = "...", cwd = "...", wait = true }`; they run in
  `frontend-dir`.
- Changing `app.toml` during `dev` restarts the app.
- One-off overrides: `pytauri-next dev -c '{"app":{"windows":[{"title":"Test"}]}}'` or
  `-c extra.toml` (merged for that run only).

## Capabilities

`capabilities/*.toml` (or `.json`) grant permissions to windows by label:

```toml
identifier = "default"
description = "Capability for the main window"
windows = ["main"]
permissions = [
    "core:default",              # events, window, app, path APIs
    "pytauri-next:default",      # pyInvoke(): required for any Python command
    "fs:allow-download-write",   # finer than the plugin's default set
    { identifier = "http:default", allow = [{ url = "https://api.example.com/*" }] },
]
```

Enabled plugins already get `<plugin>:default`; add entries here only for extra or
scoped permissions. A new window label needs to be listed in `windows` to call Python.
"Command not allowed" / "not allowed by ACL" errors in the console mean a missing
permission here.

## [tool.pytauri-next]

```toml
[tool.pytauri-next]
app = "my_app:main"               # required: module:function that calls run(commands)
ts-client = "src/client"          # where gen-ts writes apiClient.ts and _apiTypes.d.ts
# app-dir = "src-python/my_app"   # dir of app.toml; default: found automatically
# frontend-dir = "."              # where frontend commands run; default: nearest package.json
# frontend-dist = "dist"          # copied into the package by build (set by `init`)
# python = "3.12"                 # Python embedded in bundles; default: the running one
# json2ts = "npx json2ts"         # default: node_modules/.bin/json2ts
# updater-url = "https://github.com/me/my-app/releases/latest/download"
```

```toml
[tool.pytauri-next.android]
index-urls = ["https://pypi.flet.dev"]   # Android wheels that are not on PyPI; pydantic needs it

[tool.pytauri-next.ios]
index-urls = ["https://pypi.flet.dev"]   # the same for iOS; also: orientation, fullscreen, team, exclude
exclude = ["numpy/f2py"]                  # files left out, relative to site-packages
edge-to-edge = false                      # true: the page goes under the system bars
fullscreen = false                        # true: no system bars, the screen stays on (games)
orientation = "auto"                      # "portrait" or "landscape"
sources = false                           # true: keep the .py in a release
```

Other parts of `pyproject.toml` that matter:

```toml
[project]
dependencies = ["pytauri-next-wheel >= 0.9.20", "pydantic >= 2", "anyio >= 4"]
# every dependency is embedded in the bundles: keep them lean

[project.gui-scripts]
my-app = "my_app:main"            # launcher when installed as a wheel (no console on Windows)

[dependency-groups]
dev = ["pytauri-next-cli >= 0.9.13", "debugpy >= 1.8"]

[tool.hatch.build]
artifacts = ["src-python/my_app/frontend/"]   # ship the git-ignored built frontend
```

Add Python dependencies with `uv add <pkg>` (they must be importable inside the bundle,
so never rely on globally installed packages).
