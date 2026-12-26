# Android

The app that you write for the computer also runs on phones: the same Python, the same page, the same
project. You do not need to know Android, Kotlin, Java or Rust.

```text
my-app/
├── src/                  the page (HTML, CSS, TypeScript)   ──┐
├── src-python/my_app/    the Python code                      ├──▶  Windows, macOS, Linux
│                                                              └──▶  Android
└── src-android/          made for you: the Android project
```

## The fastest way: PyTauri Go

Nothing to install but an app on the phone: scan a code, and your project opens. See
**[Try it with PyTauri Go](android-go.md)**. To make your own app, follow the steps below.

## Never made an Android app? Follow these steps

1. **[Install the tools](android-install.md)**: Android Studio, and a phone or an emulator. 30 minutes, once.
2. **[Your first Android app](android-first-app.md)**: from an empty folder to an app on your phone, with a
   button, a vibration and a notification.
3. **[Work on your app](android-dev.md)**: see each change on the phone in a second.
4. **[Phone features](phone.md)**: notifications, background, camera, GPS, sensors, fingerprint.
5. **[Name, icon, colors](android-customize.md)**: make it yours.
6. **[Share and publish](android-publish.md)**: an APK for your friends, then Google Play.

Something does not work? **[Help with Android](android-help.md)** has the usual errors, with the solution.

## The commands

Run them in the folder of your project. That is all there is:

| Command | What for |
| --- | --- |
| `uv run pytauri-next go` | without Android Studio: the app in [PyTauri Go](android-go.md) |
| `uv run pytauri-next android dev` | every day: the app on the phone, updated when you save a file |
| `uv run pytauri-next android run` | the app alone on the phone, without your computer |
| `uv run pytauri-next android keystore` | once: the key that signs your app |
| `uv run pytauri-next android build` | the file for Google Play; `--apk` for a file to share |

And `uv run pytauri-next info` says if something is missing on your computer.

::: warning Experimental
The Android side is young: names may still change between versions. It was tested on a Pixel 6 with
Android 17, and on emulators with Android 14. Apps run on Android 7 and later. For iPhones, see [iPhone and iPad](ios.md).
:::

## Words you will meet

| Word | Meaning |
| --- | --- |
| **APK** | An Android app in one file, that you can send to someone |
| **AAB** | The format that Google Play wants; it makes the APK of each phone from it |
| **SDK** | Google's tools to make Android apps; Android Studio installs them |
| **Emulator** | A phone in a window of your computer |
| **USB debugging** | A setting of the phone that lets your computer install apps on it |
| **Permission** | What Android asks the user before an app uses the camera, the location... |
| **Gradle** | The tool that builds the APK. PyTauri runs it for you |
| **Kotlin** | The language of Android. Only for what PyTauri does not do yet |

## How it works

Your Python code runs on the phone itself, with the official CPython 3.14 for Android. There is no server,
and the app works without internet. The page is shown by the WebView, Android's own browser, and calls
Python like on a computer.

The native part (Tauri, the plugins) comes already compiled with `pytauri-next-wheel`: nothing native is
compiled on your computer, which is why Rust is not needed.

## Not on Android

The plugins autostart, global-shortcut, positioner, single-instance, updater and window-state only make sense
on a computer: the same `app.toml` works, and they are left out. An app has one window. WebGPU depends on the
version of the WebView; three.js falls back to WebGL 2.
