# Help with iOS

Start with this command: it says what is missing.

```sh
uv run pytauri-next info
```

## Before the build

**`Xcode is needed`**

Install Xcode from the App Store, and open it once. If it is installed, tell it to the terminal:

```sh
sudo xcode-select -s /Applications/Xcode.app
```

**`no simulator`**

Xcode → **Settings → Components**: click **Get** next to iOS.

**`... is not on PyPI for iOS`**, or **`could not install the dependencies for iOS`**

A package has no version for iOS. Check that `pyproject.toml` has this:

```toml
[tool.pytauri-next.ios]
index-urls = ["https://pypi.flet.dev"]
```

The rest is like on Android: see [Python Packages](android-packages.md#what-cannot-work). A package in C or Rust without a
version for iOS is built from its source if it can be.

**`the app needs pytauri-next-wheel 0.9.20 or later`**

Your project is older: `uv sync --upgrade-package pytauri-next-wheel --upgrade-package pytauri-next-cli`.

## During the build

**`xcodebuild failed`**

The lines above have the errors of Xcode, in short. All of its output is in `target/ios/xcodebuild.log`.

**`Signing for "App" requires a development team`**, **`several teams can sign the app`**

Only for a real iPhone: see [On your own iPhone](ios-publish.md#on-your-own-iphone).

**`No space left on device`**

The simulators and Xcode are big. `xcrun simctl delete unavailable` removes the simulators that no longer work, and
Xcode → **Settings → Components** the old systems.

## When the app runs

**A red screen**

Your Python code has an error. The first yellow line is where; fix it and save.

**The app closes at once when it uses the camera, the location...**

iOS closes an app that does not say why. Add the table of the feature to `app.toml` (`[plugins.camera]`), or the key to
the [plugin](ios-swift.md#a-permission).

**The page stays white**

- In `ios dev`: does the page work in the browser of your Mac, at the address in the terminal?
- Look at its errors: Safari of the Mac → **Settings → Advanced → Show features for web developers**, then menu
  **Develop → Simulator → your app**.
- Did the simulator just start? Its first page can take several minutes on a Mac that is busy, in Safari too. Leave it open:
  the next ones take a second.

**`this device has no gyroscope`, `no flashlight`**

The simulator has no sensor, no flashlight, no battery, and its camera takes no picture. Try on a real iPhone.

**The notifications do not come**

The user refused them: iOS only asks once. In the simulator, remove the app, or change it in **Settings**.

**The location is wrong in the simulator**

Choose one: **Features → Location** in the menu of the simulator.

**`print()` shows nothing**

`ios dev` and `ios run` show it in the terminal. For an app started by hand, look in **Console**, the app of macOS.

## Still blocked?

[Open an issue](https://github.com/tsiresymila1/pytauri/issues), with the result of `uv run pytauri-next info` and the
last lines of the terminal.
