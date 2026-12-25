# iPhone and iPad

The app that you write for the computer also runs on iPhones: the same Python, the same page, the same project as
for [Android](android.md). You do not need to know Swift or Rust.

```text
my-app/
├── src/                  the page (HTML, CSS, TypeScript)   ──┐
├── src-python/my_app/    the Python code                      ├──▶  Windows, macOS, Linux
│                                                              ├──▶  Android
│                                                              └──▶  iPhone, iPad
└── src-ios/              made for you: the Xcode project
```

**You need a Mac.** Apple only gives the tools for iPhones on macOS, and PyTauri needs a Mac with an Apple processor
(M1 or later). To try your app, a simulator is enough: an iPhone in a window of your Mac, free, without an account.

## Never made an iPhone app? Follow these steps

1. **[Your first iPhone app](ios-first-app.md)**: install Xcode, then see your app in the simulator.
2. **[Phone features](phone.md)**: notifications, camera, GPS, sensors, Face ID. The same Python as on Android.
3. **[On a real iPhone, then the App Store](ios-publish.md)**.

Something does not work? **[Help with iOS](ios-help.md)** has the usual errors, with the solution.

## The commands

Run them in the folder of your project:

| Command | What for |
| --- | --- |
| `uv run pytauri-next ios dev` | every day: the app in the simulator, updated when you save a file |
| `uv run pytauri-next ios run` | the app alone, without the server of your Mac |
| `uv run pytauri-next ios build` | the file for the App Store (`.ipa`) |

And `uv run pytauri-next info` says if something is missing on your Mac.

::: warning New
The iOS side is new. It was tested in the simulator, on iOS 26 and iOS 18. The commands for a real iPhone and for the
App Store are there, but nobody has used them for long: tell us what happens. Apps run on iOS 15 and later.
:::

## What is different from Android

| | Android | iPhone |
| --- | --- | --- |
| Computer to make it | Windows, macOS, Linux | a Mac |
| Try it without a phone | emulator | simulator, faster |
| Give it to a friend | send the APK | through Apple: [TestFlight](ios-publish.md#give-it-to-some-people) |
| To publish | 25 $ once | 99 $ a year |
| Work [when the app is closed](android-background.md#on-an-iphone) | yes | very little: iOS decides |
| Permissions | a dialog | a dialog with **your** sentence, that Apple reads |

## How it works

Your Python code runs on the iPhone itself, with CPython 3.14 for iOS, built by the
[BeeWare](https://beeware.org) project. There is no server, and the app works without internet. The page is shown by
WebKit, the engine of Safari.

The native part (Tauri, the plugins) comes already compiled with `pytauri-next-wheel`. Xcode only compiles some small
Swift files and signs the app. Apple forbids the apps that download code: everything is in the app.

## Not on an iPhone

The plugins autostart, global-shortcut, positioner, single-instance, updater and window-state only make sense on a
computer: the same `app.toml` works, and they are left out. An app has one window. There is no light sensor for the
apps, and no other program can be started (`subprocess`).
