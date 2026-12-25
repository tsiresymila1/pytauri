# iOS

The app without Rust (`app.toml`) runs on iPhones as it is. Same Python, same page, same phone modules as Android: read
`android.md` for the recipes, and this file for what differs. Needs `pytauri-next-wheel >= 0.9.20`,
`pytauri-next-cli >= 0.9.13`, a Mac with an Apple processor and Xcode ≥ 16.

## Facts to know

- **Never write Rust, never run `tauri ios` or `cargo`.** `src-ios/` is made by the CLI: commit it. `src-ios/.pytauri/` is
  written again at each build (git-ignored): never edit it.
- CPython 3.14 on the device, `sys.platform == "ios"`. No `subprocess`. The app itself is read-only: write in `data_dir()`.
- `from pytauri_wheel.mobile import IS_IOS, IS_ANDROID, IS_MOBILE, MobilePlugin, MobilePluginError`.
- **A permission needs a sentence in `Info.plist`, or iOS kills the app.** The `[plugins.x]` tables add them; write a real one
  with `reason = "..."` in `camera`, `location`, `sensors`, `biometric`. Other keys: `src-ios/App/Info.plist`.
- Background is weak: a service goes on ~30 s after the user leaves (longer only with `service_type = "location"` or
  `"mediaPlayback"`), in the same process; iOS chooses when a periodic task runs. For a precise time, plan a notification
  (`at=`).
- The simulator has no sensors, flashlight nor battery level, and its camera takes no picture: catch `MobilePluginError`.

## Commands

```bash
uv run pytauri-next info                                  # Xcode, simulators
uv run pytauri-next ios dev                               # hot reload; keys r q h b as in dev.md
uv run pytauri-next ios dev --device "iPhone 16e"         # name or UDID; a wrong name lists them
uv run pytauri-next ios run --release --no-logs           # what a user gets
uv run pytauri-next ios build --simulator                 # check a release build without signing
uv run pytauri-next ios build                             # signed .ipa for the App Store
```

Ask the user before anything on their real iPhone or with their Apple account: `ios build` and `--device <iPhone>` register
the app at Apple.

Look at the result: `xcrun simctl io booted screenshot /tmp/s.png`. Files of the app:
`xcrun simctl get_app_container booted <identifier> data`. Permissions: `xcrun simctl privacy booted grant location <identifier>`
(it stops the app). Location: `xcrun simctl location booted set 48.85,2.29`.

## Settings

```toml
# pyproject.toml
[tool.pytauri-next.ios]
index-urls = ["https://pypi.flet.dev"]   # iOS wheels; pydantic needs it
orientation = "auto"                     # portrait, landscape
fullscreen = false
team = "ABCDE12345"                      # signs for iPhones; or PYTAURI_IOS_TEAM
exclude = []                             # patterns in site-packages
sources = false
```

```toml
# app.toml
[bundle.ios]
bundleVersion = "1.2.0.1"                # default: `version`; higher for each upload
```

The identifier: `_` becomes `-`.

## Swift plugins

In any Python package: `ios/plugin.toml` and `.swift` files (next to `android/`, for both).

```toml
name = "volume"
class = "VolumePlugin"
enabled-by = "volume"            # optional: only with [plugins.volume] in app.toml
[info]                           # goes to Info.plist
NSMicrophoneUsageDescription = "To measure the noise."
```

```swift
import UIKit

final class VolumePlugin: Plugin {                  // no import: Plugin, Call and PluginError are in the app
  override func setup() {
    command("set") { call in                        // on the main thread; it can `await`
      let level = try call.int("level", 5)          // string double bool strings; the default is optional
      if level > 10 { throw PluginError("too loud") }
      return ["level": level]                       // nil, Bool, number, String, dictionary, array
    }
    command("watch") { call in                      // events
      let timer = Timer.scheduledTimer(withTimeInterval: 1, repeats: true) { _ in call.send(1) }
      call.onClose { timer.invalidate() }
      return nil
    }
  }
}
```

- Called like Kotlin: `MobilePlugin("volume")`, `call`, `stream`.
- `try viewController` to present a screen; override `onLaunch()`, `onResume()`, `onPause()`.
- Delegates that iOS calls must use the versions with a completion handler, not `async` ones.
- `uv run pytauri-next plugin new NAME --mobile` makes a package with both sides.

## Errors

| Message | What to do |
|---|---|
| `Xcode is needed` | install and open it; `sudo xcode-select -s /Applications/Xcode.app` |
| `could not install the dependencies for iOS` | `index-urls` above; a package with C or Rust may have no iOS version |
| `xcodebuild failed` | the errors are above it; all the output in `target/ios/xcodebuild.log` |
| `several teams can sign the app` | ask the user which one, write `team` |
| the app closes when it uses a feature | the `UsageDescription` is missing |
| `add [plugins.x] to app.toml` | do it: the Swift side is only in the apps that enable it |
| red screen `The app cannot start` | the first yellow line is where |
