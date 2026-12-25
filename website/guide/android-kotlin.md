# Write Kotlin

You need this page only if the phone does something that [PyTauri does not give yet](phone.md#the-list): NFC, Bluetooth, the
contacts... Kotlin is the language of Android. You write a small class, and Python calls it.

## Example: the volume of the phone

**1. Two files** in your Python package, in a folder that is named `android`:

```text
src-python/my_app/
├── __init__.py
└── volume/
    ├── __init__.py
    └── android/
        ├── plugin.toml
        └── VolumePlugin.kt
```

`plugin.toml` says what the plugin is:

```toml
name = "volume"
class = "com.example.volume.VolumePlugin"
```

`VolumePlugin.kt` is the code:

```kotlin
package com.example.volume

import android.media.AudioManager
import pytauri.Call
import pytauri.Command
import pytauri.Plugin

class VolumePlugin : Plugin() {
  private val audio get() = context.getSystemService(AudioManager::class.java)

  @Command
  fun get(): Int = audio.getStreamVolume(AudioManager.STREAM_MUSIC)

  @Command
  fun set(call: Call) {
    audio.setStreamVolume(AudioManager.STREAM_MUSIC, call.int("level"), 0)
  }
}
```

**2. Call it** from `volume/__init__.py`:

```python
"""The volume of the music."""

from pytauri_wheel.android import AndroidPlugin

_plugin = AndroidPlugin("volume")


async def get() -> int:
    return await _plugin.call("get")


async def set_level(level: int) -> None:
    await _plugin.call("set", {"level": level})
```

**3. Save.** `android dev` builds the APK again, and `await volume.get()` works in your commands.

## The rules

- The class extends `pytauri.Plugin`. Its package and its name are those of `class` in `plugin.toml`.
- Python can call the functions with `@Command`. They take nothing, or a `Call`.
- What the function **returns** arrives in Python: `null`, a boolean, a number, a string, a `Map`, a `List`.
- An exception becomes an `AndroidPluginError` in Python. For a message of yours: `throw PluginException("no sound")`.

The arguments are read by their names. The second value is used when Python does not give it:

```kotlin
call.string("name")
call.int("level", 5)      // also long, double, boolean
call.strings("tags")      // a list
```

## Events

For something that goes on, like a sensor, send as many values as you want:

```kotlin
@Command
fun watch(call: Call) {
  val timer = kotlin.concurrent.fixedRateTimer(period = 1000) { call.send(get()) }
  call.onClose { timer.cancel() } // Python no longer listens
}
```

```python
async with _plugin.stream("watch") as levels:
    async for level in levels:
        print(level)
```

## Permissions

Write them in `plugin.toml`, then ask the user when you need them:

```toml
permissions = ["android.permission.RECORD_AUDIO"]
```

```kotlin
if (!requestPermissions(android.Manifest.permission.RECORD_AUDIO)) {
  throw PluginException("the microphone is not allowed")
}
```

`requestPermissions` waits for the answer.

## Wait for Android

Many functions of Android answer later, in a callback. `waitFor` waits for it:

```kotlin
@Command
fun ask(call: Call): Boolean = waitFor { answer ->
  onMain {
    android.app.AlertDialog.Builder(activity)
      .setMessage(call.string("question"))
      .setPositiveButton("Yes") { _, _ -> answer.complete(true) }
      .setNegativeButton("No") { _, _ -> answer.complete(false) }
      .setCancelable(false)
      .show()
  }
}
```

- Commands do not run on the main thread, so they can be slow. What touches the screen goes in `onMain { }`.
- `startForResult(intent)` opens another app, and waits for its result.
- `context` always exists. `activity` is the screen of the app: it does not exist in a [service](android-background.md).
- `onResume()`, `onPause()` and `onNewIntent(intent)` can be overridden.

## More in `plugin.toml`

```toml
name = "volume"
class = "com.example.volume.VolumePlugin"
permissions = []
features = []  # hardware, e.g. ["android.hardware.nfc"]: never required to install the app
dependencies = ["androidx.biometric:biometric:1.1.0"]  # libraries of Android
enabled-by = "volume"  # only in the apps that have [plugins.volume] in app.toml
```

If you need a `<service>` or a `<receiver>`, put an `AndroidManifest.xml` next to it: it is merged with the one of the app.

## Share it with others

```sh
uv run pytauri-next plugin new my-tools --android
```

It makes a package with the Python side, the Kotlin side and a test, ready for PyPI. Apps then only do `uv add`.
[More about plugins](write-a-plugin.md).
