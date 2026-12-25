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

- `pytauri-next-wheel` 0.9.18 and `pytauri-next-cli` 0.9.11, or later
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

`android dev` builds the APK once. Then changes go to the device in a second or two, without another one:

| You change | What happens |
| --- | --- |
| The frontend | Vite updates the page |
| A `.py` | [Hot reload](../reference/cli.md#hot-reload); the page and its state stay |
| `uv add`, `uv remove` | The new packages are copied to the device, native ones too, and the app restarts |
| `app.toml`, `capabilities/` | The app restarts |
| Kotlin, a new `[plugins.x]` | The APK is built again, and the app restarts |

`r` restarts the app, `b` builds the APK again, `q` stops. If the phone is unplugged, `dev` waits for it.

A [background service](phone.md#in-the-background) keeps the code it started with until the app restarts.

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
A small app is an APK of about 21 MB; Google Play sends about as much. Installed, it takes 80 MB. To go further:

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

## Back, and when the app starts again

Back goes to the previous page, then to the home screen: the app stays as it was. Android may stop it
there, to free memory, and starts it from the beginning the next time. Save what matters when it changes,
with the [store](store.md) or [SQL](sql.md), not when the app closes.

If Python stops because of an error, a dialog says so; in a debug build, it has the traceback.
`android run` shows the logs, with the time that the page took to be ready.

## Camera, notifications, background

They have a Python module: see [Phone Features](phone.md).

## Kotlin plugins

For the rest of Android, write a class in an `android/` directory of any Python package: your app's, or a
dependency's. `pytauri-next plugin new my-tools --android` creates one to publish.

```toml
# my_app/battery/android/plugin.toml
name = "battery"
class = "com.example.battery.BatteryPlugin"
permissions = []        # e.g. ["android.permission.CAMERA"]
dependencies = []       # Maven, e.g. ["androidx.biometric:biometric:1.1.0"]
```

```kotlin
// my_app/battery/android/BatteryPlugin.kt
package com.example.battery

import android.os.BatteryManager
import pytauri.Call
import pytauri.Command
import pytauri.Plugin

class BatteryPlugin : Plugin() {
  private val battery get() = context.getSystemService(BatteryManager::class.java)

  @Command
  fun level(): Int = battery.getIntProperty(BatteryManager.BATTERY_PROPERTY_CAPACITY)

  @Command
  fun watch(call: Call) {
    val timer = kotlin.concurrent.fixedRateTimer(period = call.long("every", 1000)) {
      call.send(level())
    }
    call.onClose { timer.cancel() }
  }
}
```

```python
from pytauri_wheel.android import AndroidPlugin

battery = AndroidPlugin("battery")

level = await battery.call("level")

async with battery.stream("watch", {"every": 500}) as levels:
    async for level in levels: ...
```

- A command **returns** its answer: `null`, a boolean, a number, a string, a `Map` or a `List`. An
  exception becomes an `AndroidPluginError`.
- It does **not** run on the main thread, so it can be slow. Views and dialogs go in `onMain { }`.
- `requestPermissions(...)`, `startForResult(intent)` and `waitFor { result -> }` wait for the answer of the
  user, or of a callback: no other method to write.
- `activity` is the activity of the app; `onResume()`, `onPause()` and `onNewIntent()` can be overridden.
- `enabled-by = "battery"` in `plugin.toml`: only in the apps with `[plugins.battery]` in `app.toml`. An
  `AndroidManifest.xml` next to it, for a service or a receiver, is merged in the app's.
- The page cannot call these plugins: only your Python commands can.

[`examples/video-downloader`](https://github.com/tsiresymila1/pytauri/tree/main/examples/video-downloader)
merges video and sound with Android's own libraries, instead of ffmpeg.

## Not on Android

The plugins autostart, global-shortcut, positioner, single-instance, updater and window-state are left out:
the same `app.toml` works, and they are missing at run time. WebGPU depends on the version of the WebView;
three.js falls back to WebGL 2.
