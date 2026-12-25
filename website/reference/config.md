# Configuration Reference

## `[tool.pytauri-next]`

In the project's `pyproject.toml`.

| Key | Type | Default | Description |
|---|---|---|---|
| `app` | `str` | **required** | Entry point, `"module:function"`. The function builds and runs the app and returns the exit code. |
| `app-dir` | path | shallowest directory with `app.toml` | Directory of `app.toml`, relative to `pyproject.toml`. |
| `frontend-dir` | path | nearest directory above `app-dir` with a `package.json` | Where `beforeDevCommand` / `beforeBuildCommand` run. |
| `frontend-dist` | path | | Built frontend copied into the package's `frontend/` by `build` (set by `init`). |
| `python` | `str` | running Python, e.g. `"3.12"` | Python version embedded in the bundles. |
| `ts-client` | path | | Directory of the generated [TypeScript client](../guide/typescript.md), relative to `pyproject.toml`. |
| `json2ts` | `str` | `node_modules/.bin/json2ts` | Command converting JSON schemas to TypeScript. |
| `updater-url` | `str` | | Where update payloads are hosted: the URLs of `latest.json` (or `PYTAURI_NEXT_UPDATER_URL`). |

### `[tool.pytauri-next.android]`

See the [Android guide](../guide/android.md).

| Key | Type | Default | Description |
|---|---|---|---|
| `index-urls` | list of `str` | `[]` | Package indexes with Android wheels, after PyPI |
| `exclude` | list of `str` | `[]` | Files left out of the app: patterns relative to site-packages |
| `sources` | `bool` | `false` | Keep the `.py` files in a release |
| `edge-to-edge` | `bool` | `false` | The page also goes under the system bars |
| `fullscreen` | `bool` | `false` | The system bars are hidden, and the screen stays on (games, videos) |
| `orientation` | `str` | `"auto"` | `"portrait"` or `"landscape"`: how the phone is held |

## `app.toml`

Next to the Python package's code (`app-dir`). The app reads the whole file at startup;
the CLI reads these keys:

| Key | Command | Description |
|---|---|---|
| `productName` | `build`, `bundle` | App name: window, bundles, shortcuts |
| `version` | `build`, `bundle` | App version (default `0.1.0`) |
| `identifier` | `build`, `bundle` | Reverse domain id, e.g. `com.example.my-app` |
| `shortDescription` | `build` (Linux) | `.deb` description |
| `build.devUrl` | `dev` | Dev server URL loaded in dev mode |
| `build.beforeDevCommand` | `dev` | `str` or `{ script, cwd, wait }` |
| `build.beforeBuildCommand` | `build` | `str` or `{ script, cwd, wait }` |
| `build.frontendDist` | app | Built frontend, relative to `app.toml` |
| `app.windows` | app | Windows created at startup (`title`, `width`, `height`, `label`...) |
| `app.windows[].devtools` | app | the web inspector (right click → Inspect): on in `pytauri-next dev`, off in built apps unless `true` |
| `app.security.assetProtocol` | app | `enable = true` and a `scope` of directories: `convertFileSrc()` serves those files to the page; see [Files & Assets](../guide/files-assets.md) |
| `app.security.csp` | app | Content Security Policy of the built page (`pytauri-next new` sets a strict one). See [Security](../guide/security.md) |
| `commands.windows` | app | Python commands each window may call: `label = ["cmd", "store:*"]`, `"*"` for the others; unlisted windows call all. See [Security](../guide/security.md) |
| `app.security.capabilities` | app | Capabilities to use (default: all files of `capabilities/`) |
| `plugins.<name>` | app, `add`, `remove` | Enables a [built-in plugin](../guide/plugins.md); its keys configure it |
| `bundle.icon` | `build`, `bundle` | Icon files: `.png` (macOS, Linux), `.icns` (macOS), `.ico` (Windows) |
| `bundle.externalBin` | `dev`, `build` | Sidecars: binaries shipped next to the executable, from `<entry>-<target-triple>[.exe]` ([Sidecars](../distribute/index.md#sidecars)) |
| `bundle.android.versionCode` | `android` | What Google Play orders releases by (default: 1.2.3 is 1002003) |
| `bundle.macOS.minimumSystemVersion` | `build` (macOS) | Minimum macOS version (default `11.0`) |
| `bundle.macOS.signingIdentity`, `bundle.macOS.entitlements` | `build` (macOS) | [Signing](../distribute/macos.md#signing-and-notarization) |
| `bundle.windows.certificateThumbprint`, `digestAlgorithm`, `timestampUrl` | `build` (Windows) | [Signing](../distribute/windows.md#code-signing) |
| `bundle.createUpdaterArtifacts` | `build` | Sign the update payload and write `latest.json` ([Updates](../distribute/updates.md)) |

Projects with a `Tauri.toml` or `tauri.conf.json` instead of `app.toml` keep working.

## Capability files

`capabilities/*.toml` or `*.json` next to `app.toml` grant permissions to windows:

```toml
identifier = "default"
windows = ["main"]
permissions = ["core:default", "pytauri-next:default"]
```

| Permission | Allows |
|---|---|
| `core:default` | core APIs: events, windows, app, path... |
| `pytauri-next:default` | `pyInvoke()` |
| `<plugin>:default` | a built-in plugin's default set, e.g. `dialog:default` (granted automatically when the plugin is enabled in `app.toml`) |

