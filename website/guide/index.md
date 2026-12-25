# Introduction

PyTauri Next lets you build **desktop applications** with a **web frontend** (HTML, CSS,
TypeScript or JavaScript, any framework) and a **Python backend**. You write Python and
web code only: the native runtime ships precompiled. The same app also runs on
[Android](android.md) (experimental) and [iPhones](ios.md) (new).

```text
┌──────────────── your app (one process) ─────────────────┐
│  System webview          Native runtime        Python   │
│  ┌───────────────┐  IPC   ┌──────────────┐      ┌─────┐ │
│  │ React / Vue / │ ─────▶ │ windows,     │ ───▶ │ your│ │
│  │ Svelte / ...  │ ◀───── │ menus, tray, │ ◀─── │ code│ │
│  └───────────────┘ events │ plugins      │      └─────┘ │
└──────────────────────────────────────────────────────────┘
```

- **The frontend** runs in the operating system's webview: WebView2 on Windows, WKWebView
  on macOS, WebKitGTK on Linux. No browser engine is shipped with your app.
- **The native runtime** (`pytauri-next-wheel`, precompiled for Windows, macOS and Linux)
  owns the windows, menus, tray, dialogs and the built-in plugins.
- **Python** runs in the same process. Frontend calls go straight to your Python
  functions: there is no local HTTP server and no subprocess.

## Two ways to use it

| | `pytauri-next-wheel` (recommended) | `pytauri-next` + Rust |
|---|---|---|
| Rust toolchain | not needed | required |
| Install | `pip install pytauri-next-wheel` | Cargo + setuptools-rust |
| Project setup | `pytauri-next new` / `pytauri-next init` | [manual](../advanced/rust/getting-started.md) |
| Dev loop | `pytauri-next dev` (hot reload) | Rust tooling |
| Custom Rust code / Rust plugins | no | yes |
| Distribution | `pytauri-next build`: `.app`/`.dmg`, `.deb`/AppImage, `setup.exe` | Rust tooling |
| Android (experimental) | `pytauri-next android`  | `new --mobile` |
| iPhone (new, on a Mac) | `pytauri-next ios`  | Rust tooling |

This documentation follows the first path: **Python only**. The
[Advanced (Rust)](../advanced/rust/index.md) section covers the second one.

## Packages

| Package | What it is |
|---|---|
| [`pytauri-next`](https://pypi.org/project/pytauri-next/) | The Python API: `pytauri`, `pytauri_plugins`, `pytauri_utils` |
| [`pytauri-next-wheel`](https://pypi.org/project/pytauri-next-wheel/) | The precompiled native runtime and its built-in plugins (abi3 wheels for Windows, macOS, Linux) |
| [`pytauri-next-cli`](https://pypi.org/project/pytauri-next-cli/) | The `pytauri-next` command: `new`, `init`, `dev`, `build`, `bundle`, `add`, `info`, `icon`, `android`, `ios` |
| [`pytauri-next`](https://www.npmjs.com/package/pytauri-next) (npm) | The frontend API: `pyInvoke()`, `Channel`, events, windows and the built-in plugins |

Import names are `import pytauri`, `pytauri_plugins`, `pytauri_utils` and `pytauri_wheel`.
The frontend needs the `"pytauri-next:default"` permission (already granted in new
projects) to call Python.

## Next steps

1. Check the [prerequisites](installation.md).
2. [Create a project](quick-start.md).

