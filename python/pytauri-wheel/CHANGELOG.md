# pytauri-wheel

## [Unreleased]

## [0.9.22]

### Added

- **`pytauri_wheel.screen`**, and `pytauri-next/screen` for the page (npm 0.4.0): the color of the bars of Android, fullscreen and orientation, while the app runs. Nothing to enable.

### Fixed

- **Android**: `camera` works in an app that declares the permission of the camera.

## [0.9.21]

### Fixed

- **Android**: the bars of the system follow the dark mode when it changes while the app is open.

## [0.9.20]

### Added

- **iOS**: wheels for iPhones and simulators, for `pytauri-next ios` (CLI 0.9.13). No Rust: only Xcode.
- `pytauri_wheel.mobile`: `IS_IOS`, `IS_MOBILE`, and `MobilePlugin`, for plugins in Kotlin and in Swift.
  `pytauri_wheel.android` still works.
- `notifications`, `device`, `sensors`, `location`, `camera`, `biometric` and `background` work on iPhones.

### Changed

- An app that cannot start shows the lines of its own code only.

## [0.9.19]

### Changed

- Android: the Kotlin side comes compiled (`.aar`), and no longer as sources that each app compiles:
  `src-android/.pytauri/` goes from several MB to some hundred KB. Needs `pytauri-next-cli` 0.9.12:
  update both.

## [0.9.18]

### Added

- `pytauri_wheel.background`: services and periodic tasks that go on when the Android app is closed, in
  a Python process of their own.
- `pytauri_wheel.notifications`, `device`, `sensors`, `location`, `camera`, `biometric`: see
  [Phone Features](https://pytauri-next.vercel.app/guide/phone).
- Android: an error of Python at the start is shown, instead of an empty window.
- A red screen over the app for the errors, in `pytauri-next dev` and `android dev`.
- `data_dir()`: the directory for the files of the app, the same in its background tasks.

### Changed

- BREAKING (Android, experimental): Kotlin plugins extend `pytauri.Plugin`, and no longer use Tauri's
  classes. Commands return their answer, and do not run on the main thread.
- BREAKING (Android, experimental): `AndroidPlugin.call(on_event=)` is replaced by `stream()` and
  `listen()`; `request_permission()` takes the names of Android.
- `pytauri-next dev` (needs pytauri-next-cli 0.9.11): a hot reload reaches the modules that import what
  changed, keeps the state of the others, and restarts the background tasks; the app no longer sleeps
  behind the editor on macOS.
- Android: Back leaves the app running; the page is ready about 15% sooner.

### Fixed

- Android: the link or the button that opens the app was lost if the app had to start again.

## [0.9.17]

### Added

- Android wheels (arm64, x86_64): they hold the native side of the apps, already built, so that
  `pytauri-next android` needs neither Rust nor the NDK. The desktop-only plugins (autostart,
  global-shortcut, positioner, single-instance, updater, window-state) are not in them, and
  `app.toml` ignores them there.
- `pytauri_wheel.android`: `AndroidPlugin`, to call Kotlin plugins from Python (camera, sensors...).

## [0.9.16]

### Added

- Sidecars (`bundle.externalBin`), like Tauri: programs shipped with the app, found at run time.

## [0.9.14]

### Added

- A warning names the windows of `app.toml` that no capability lets call Python (their calls would be refused without a message).
- `[commands.windows]` in `app.toml`: the Python commands each window may call (fnmatch patterns, `"*"` for the other windows); a refused call is rejected before the command runs. Windows not listed call every command.

### Fixed

- Setting a Content Security Policy (`app.security.csp`) aborted the app at start: the file server of the wheel did not implement `csp_hashes`.

## [0.9.13]

### Added

- The `asset:` protocol (`convertFileSrc()` in the frontend): an app that enables `[app.security.assetProtocol]` with a `scope` in `app.toml` can show files of those directories in its page. It stays off otherwise.

## [0.9.12]

### Fixed

- A restart requested from inside a command (`app_handle.request_restart()`) now runs the cleanup (tasks cancelled, `lifespan` closed) before the app relaunches, instead of skipping it after a 6 s deadline (`pytauri-next-core` 0.9.4).

## [0.9.11]

### Added

- `run(lifespan=...)`: an async context manager entered before the app starts (before any command and background task) and exited when it closes, after the background tasks; its cleanup can `await`. An error on entering it is raised by `run()`.
- In `pytauri-next dev`, a warning names the line that blocks the event loop for more than 0.25 s (blocking code in an `async def`).

### Fixed

- The app never hangs on exit: a background task that ignores its cancellation, or a `def` command still running, is abandoned after `shutdown_timeout` with a warning.
- The app did not exit when a command was running at shutdown.
- SIGINT (Ctrl+C), SIGTERM and SIGHUP exit cleanly (tasks cancelled, `lifespan` closed) with `128 +` the signal; Ctrl+C did nothing and SIGTERM killed the app without cleanup.
- A restart (`relaunch()` after an update, `request_restart()`) stops the tasks and closes `lifespan` before the app is relaunched.

## [0.9.10]

### Added

- `[plugins.single-instance]` in `app.toml`: launching the app again focuses it and emits `second-instance` with `{args, cwd}`.
- `Commands.event(name)`: declare an event's payload model, typed by `pytauri-next gen-ts` (`events.ts`).

### Fixed

- The app no longer hangs when it exits while a command is running (e.g. `app_handle.exit()` from a command): running commands and background tasks are cancelled first.
- `run()` returns the code given to `exit()` (Tauri's `run_return` returned 0 on macOS).
- An exception in `run()`'s `setup` exits with code 1 and a traceback, instead of aborting.
- An exception in a Python event handler (listener, window/menu/tray event, dialog callback) is printed and the app keeps running, instead of aborting.

## [0.9.8]

### Added

- One import for an app: `from pytauri_wheel import Commands, run, AppHandle, Emitter, Channel, ...` (loaded on first use, so `pytauri_wheel` still never imports `pytauri` eagerly).
- `Commands()`: the app's commands; finds `app.toml` next to the module creating it, adds the commands of its Python plugins and keeps its native plugins; records the types for the TypeScript client.
- `run(commands, background=[...], setup=...)`: runs the app; background tasks share the commands' event loop, are cancelled when the app closes (one failing does not stop the others) and awaited for up to `shutdown_timeout` seconds.

### Changed

- Depends on `pytauri-next >= 0.9.8`: apps only need `pytauri-next-wheel` as dependency.

## [0.9.7]

### Changed

- `context_factory` raises a clear `FileNotFoundError` when the built frontend (`build.frontendDist`) has no `index.html`, instead of the app failing with "asset not found: index.html".

## [0.9.6]

0.9.5 was tagged but not published; its changes are part of 0.9.6.

### Added

- Python plugins whose factory takes `app_config` receive the app config (e.g. for its `identifier`).
- `plugins(app_dir, commands)`: `[plugins.<name>]` tables of `app.toml` also enable Python plugins, i.e. the `pytauri_next.plugins` entry points (`store`, `sql` and plugins published on PyPI). Each is created with its table as keyword arguments and installed into `commands`; built-in plugins are still returned for `builder.build(plugins=...)`.

## [0.9.4]

### Added

- `app.toml`: the app config, next to `capabilities/`. Without `tauri.conf.json` / `Tauri.toml`, `context_factory` reads it (requires `tomli` on Python 3.10).
- Built-in plugins enabled from `app.toml`: each `[plugins.<name>]` table enables one (its keys configure it) and grants its `<name>:default` permissions to every window. `pytauri_wheel.lib.plugins(app_dir)` returns them for `builder.build(plugins=...)`.

## [0.9.3]

### Fixed

- The size settings of 0.9.2 now apply to the published wheels, which are built from the sdist, outside the workspace `Cargo.toml` (`setup.py` sets `CARGO_PROFILE_RELEASE_*`).

## [0.9.2]

### Changed

- Smaller extension module, as it ships in every app: release builds use `lto = true`, `codegen-units = 1`, `opt-level = "s"` and `strip = true` (macOS arm64: 31 MB -> 13 MB).

## [0.9.1]

### Changed

- Build one `abi3` wheel per platform (`cp310-abi3`, CPython >= 3.10) instead of one wheel per Python version: 6 builds per release instead of 28, and new Python versions work without a new release.
- Wheels target macOS 11.0 (`macosx_11_0_*`) and use `manylinux_{glibc}_*` tags on Linux.

### Removed

- Python 3.9 wheels (end of life since October 2025). On Python 3.9, `pytauri-next-wheel` 0.9.0 still installs.

## [0.9.0]

### Changed

- chore(deps): bump `pyo3` to `0.29` (fixes GHSA-36hh-v3qg-5jq4).

## [0.8.0]

### Highlights

#### Support `dict` as input for `context_factory(tauri_config)`

> - [#262](https://github.com/pytauri/pytauri/pull/262) - feat: support json `str | bytes` or `dict` as input for `tauri::Config`.

You can now provide a JSON `str`, `bytes`, or a `dict` as the input to `context_factory(tauri_config)`. If a `str` or `bytes` is provided, it will be deserialized into a JSON object.

??? example

    ```python
    tauri_config = {
        "build": {
            "frontendDist": "http://localhost:1420",
        },
    }
    # or use json str/bytes
    tauri_config = json.dumps(
        {
            "build": {
                "frontendDist": "http://localhost:1420",
            },
        }
    )
    ```

### BREAKING

- [#220](https://github.com/pytauri/pytauri/pull/220) - feat: support registering plugin from python.

    See: <https://pytauri.github.io/pytauri/0.8/usage/pytauri-wheel/#pytauri-plugins>.

    The parameters `pytauri_wheel.builder_factory(opener, clipboard_manager, dialog, fs, notification)` have been removed. Please use `pytauri.BuilderArgs.plugins` or `pytauri.Apphandle.plugin` to manually register plugins.

    !!! tip "Migration"
        === "current"
            ```python
            from pytauri_plugins import clipboard_manager, dialog, fs, notification, opener
            from pytauri_wheel.lib import builder_factory

            builder = builder_factory()
            app = builder.build(
                context=...,
                invoke_handler=...,
                plugins=[
                    opener.init(),
                    clipboard_manager.init(),
                    dialog.init(),
                    fs.init(),
                    notification.init(),
                ],
            )
            ```
        === "previous"
            ```python
            from pytauri_wheel.lib import builder_factory

            builder = builder_factory(
                opener=True, clipboard_manager=True, dialog=True, fs=True, notification=True
            )
            app = builder.build(
                context=...,
                invoke_handler=...,
            )
            ```

### Added

- [#265](https://github.com/pytauri/pytauri/pull/265) - feat(pytauri): add `WebviewWindowBuilder` bindings.

    Enabled `pytauri/tauri-macos-private-api` feature.

- [#259](https://github.com/pytauri/pytauri/pull/259) - feat(pytauri): more `WebviewWindow` and `AppHandle` bindings.

    Enabled `pytauri/tauri-devtools` feature.

- [#220](https://github.com/pytauri/pytauri/pull/220) - feat: support registering plugin from python.

    Enabled following pytauri plugin features:

    ```toml
    [
        "plugin-notification",
        "plugin-dialog",
        "plugin-clipboard-manager",
        "plugin-fs",
        "plugin-opener",
        "plugin-autostart",
        "plugin-deep-link",
        "plugin-http",
        "plugin-os",
        "plugin-persisted-scope",
        "plugin-positioner",
        "plugin-process",
        "plugin-shell",
        "plugin-single-instance",
        "plugin-updater",
        "plugin-upload",
        "plugin-websocket",
        "plugin-window-state",
        "plugin-global-shortcut",
    ]
    ```

## [0.7.0]

### Fixed

- [#175](https://github.com/pytauri/pytauri/pull/175) - fix: bump `tauri-plugin-*` to fix rust docs build failures on `docs.rs`.

    See [tauri-apps/tauri#13597](https://github.com/tauri-apps/tauri/pull/13597#issuecomment-2961321899) for details.

    - `tauri-plugin-opener = { version = "2.3.0" }`
    - `tauri-plugin-clipboard-manager = { version = "2.2.3" }`
    - `tauri-plugin-dialog = { version = "2.2.2" }`
    - `tauri-plugin-fs = { version = "2.3.0" }`
    - `tauri-plugin-notification = { version = "2.2.3" }`

## [0.6.0]

### Added

- [#165](https://github.com/pytauri/pytauri/pull/165) - feat: enable `tauri-plugin-notification` and integrate `pytauri_plugins`.

## [0.5.0]

### Highlights

- [#139](https://github.com/pytauri/pytauri/pull/139) - feat: add support for the `windows-11-arm` platform wheel.

## [0.4.0]

the first release

[unreleased]: https://github.com/pytauri/pytauri/tree/HEAD
[0.9.1]: https://github.com/tsiresymila1/pytauri/releases/tag/py/pytauri-next-wheel/v0.9.1
[0.9.0]: https://github.com/pytauri/pytauri/releases/tag/py/pytauri-wheel/v0.9.0
[0.8.0]: https://github.com/pytauri/pytauri/releases/tag/py/pytauri-wheel/v0.8.0
[0.7.0]: https://github.com/pytauri/pytauri/releases/tag/py/pytauri-wheel/v0.7.0
[0.6.0]: https://github.com/pytauri/pytauri/releases/tag/py/pytauri-wheel/v0.6.0
[0.5.0]: https://github.com/pytauri/pytauri/releases/tag/py/pytauri-wheel/v0.5.0
[0.4.0]: https://github.com/pytauri/pytauri/releases/tag/py/pytauri-wheel/v0.4.0
