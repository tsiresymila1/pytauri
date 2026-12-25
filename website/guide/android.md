# Android

The app you wrote for the desktop runs on Android: same Python, same frontend, same `app.toml`.
No Rust to write, nor to install.

```sh
pytauri-next android dev        # on a phone or an emulator, with hot reload
pytauri-next android run        # a debug APK, installed and started
pytauri-next android build      # the release for Google Play (AAB); --apk for an APK
```

::: warning Experimental
Tested on emulators with Android 14 (arm64 and x86_64), not yet on a real phone. Apps are built on Windows,
macOS and Linux. iOS is not supported.
:::

## What you need

- `pytauri-next-wheel` 0.9.17 and `pytauri-next-cli` 0.9.10, or later
- the Android SDK (Android Studio installs it), found in its usual place or with `ANDROID_HOME`
- Java 17 or later
- [uv](https://docs.astral.sh/uv/)

The first command creates `src-android/`, a Gradle project. Commit it: its manifest, its resources and
`MainActivity.kt` are yours to edit. What each build writes again is in `src-android/.pytauri/`, ignored
by git: it follows `app.toml` and `pyproject.toml` (name, version, plugins, background color).

Nothing native is compiled on your computer. The Android wheel of `pytauri-next-wheel` brings Tauri and
the plugins, already built, and python.org brings CPython 3.14.

An emulator that crawls draws in software: start it with `emulator -avd NAME -gpu host`.

## Hot reload

`android dev` builds the APK once, then only when a dependency, a Kotlin file or the project changes.

| You change | What happens |
| --- | --- |
| The frontend | Vite updates the page |
| A `.py` | The module is reloaded; the page and its state stay |
| `app.toml`, `capabilities/` | The app restarts |
| Kotlin | The APK is built again, and the app restarts |

## Packages

Dependencies are installed as Android wheels. Pure Python packages always work. For the others, in
this order:

1. **PyPI**, where Android wheels are arriving (numpy, aiohttp, markupsafe...)
2. **the indexes you add.** [Flet's](https://pypi.flet.dev) has many: pandas, scipy,
   opencv-python, pillow, cryptography, lxml, pydantic-core...
3. **the source**, built automatically once. Only here do you need the Android NDK and, for a package in
   Rust, [Rust](https://rustup.rs) with `rustup target add aarch64-linux-android`. C is compiled with
   [cibuildwheel](https://cibuildwheel.pypa.io), which downloads its own NDK (2.4 GB)

```toml
# pyproject.toml
[tool.pytauri-next.android]
index-urls = ["https://pypi.flet.dev"]
```

New projects have this index: pydantic needs it. It is run by [Flet](https://flet.dev), not by PyPI:
remove it if your app only takes packages from PyPI.

A package whose C code does not support ARM or Clang has to be fixed at its source. Versions can differ
from `uv.lock`: the newest one with an Android wheel is taken. A package that runs other programs
(`ffmpeg`, `git`) does not find them on a phone.

## Release

```sh
pytauri-next android keystore                 # once: the key that signs your updates
set -a; . ~/.pytauri-next/my_app.env; set +a
pytauri-next android build
```

Back up the key and its password, and keep them out of git: without them, you cannot update your app.
In CI, set `PYTAURI_ANDROID_KEYSTORE`, `PYTAURI_ANDROID_KEYSTORE_PASSWORD`, `PYTAURI_ANDROID_KEY_ALIAS` and
`PYTAURI_ANDROID_KEY_PASSWORD`.

`--target x86_64` adds emulators on Intel and ChromeOS; Google Play sends each device its own
architecture. CPython 3.14 has no 32-bit version for Android.

Google Play wants a higher `versionCode` for each release. It comes from `version`: 1.2.3 is 1002003. Set
another with `[bundle.android] versionCode` in `app.toml`.

## Size and start

Releases ship bytecode only, without tests and type stubs.
A small app is about 37 MB, of which Python and OpenSSL 12. To go further:

```toml
[tool.pytauri-next.android]
exclude = ["numpy/f2py", "babel/locale-data/[!ef]*"]   # relative to site-packages
sources = true                                      # keep the .py, for a package that reads them
```

The imports of your app are most of its start: import `pandas` or `numpy` in the function that uses them.

## The screen

The page stays between the system bars, and above the keyboard. The bars take the `backgroundColor` of
the window in `app.toml`. A game can use the whole screen and leave room itself, with
`env(safe-area-inset-top)`:

```toml
[tool.pytauri-next.android]
edge-to-edge = true
```

## When the app starts again

Android may stop an app in the background, and starts it from the beginning after Back, or after some
changes of the settings. Python then starts again too: save what matters when it changes, with the
[store](store.md) or [SQL](sql.md), not when the app closes.

## Camera, sensors: Kotlin plugins

What only Android's API gives is written in Kotlin, in an `android/` directory of any Python package: your
app's, or a dependency's. `pytauri-next plugin new my-tools --android` creates one to publish.

```toml
# my_app/sensors/android/plugin.toml
name = "sensors"
class = "com.example.sensors.SensorsPlugin"
permissions = []        # e.g. ["android.permission.CAMERA"]
dependencies = []       # Maven, e.g. ["androidx.biometric:biometric:1.1.0"]
```

```kotlin
// my_app/sensors/android/SensorsPlugin.kt
@TauriPlugin
class SensorsPlugin(private val activity: Activity) : Plugin(activity) {
  @Command
  fun battery(invoke: Invoke) {
    val manager = activity.getSystemService(Context.BATTERY_SERVICE) as BatteryManager
    val level = manager.getIntProperty(BatteryManager.BATTERY_PROPERTY_CAPACITY)
    invoke.resolve(JSObject().put("level", level))
  }
}
```

```python
from pytauri_wheel.android import IS_ANDROID, AndroidPlugin

sensors = AndroidPlugin("sensors")


@commands.command()
async def battery() -> int | None:
    return (await sensors.call("battery"))["level"] if IS_ANDROID else None
```

- **Events** (a gyroscope, a progress): `await sensors.call("start", on_event=callback)` gives the Kotlin
  arguments a `channel`, and `callback` gets what is sent to it.
- **Permissions**: `await camera.request_permission("camera")` shows Android's dialog, for an alias
  declared with `@TauriPlugin(permissions = [Permission(...)])`.
- `@Command` methods run on the main thread: do slow work in another one.
- The page cannot call these plugins: only your Python commands can.

[`examples/phone`](https://github.com/tsiresymila1/pytauri/tree/main/examples/phone) has the gyroscope and the
camera; [`examples/video-downloader`](https://github.com/tsiresymila1/pytauri/tree/main/examples/video-downloader)
merges video and sound with Android's own libraries, instead of ffmpeg.

## Not on Android

The plugins autostart, global-shortcut, positioner, single-instance, updater and window-state are left out:
the same `app.toml` works, and they are missing at run time. WebGPU depends on the version of the WebView;
three.js falls back to WebGL 2.
