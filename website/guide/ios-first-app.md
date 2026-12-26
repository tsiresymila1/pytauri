# Your First iPhone App

We will see an app in the iPhone simulator of your Mac. Allow one hour the first time: almost all of it is the
download of Xcode.

## 1. Install Xcode

Xcode is Apple's program to make apps. It is free, and big: keep 30 GB of free space.

1. Open the **App Store** of your Mac, look for **Xcode**, and install it.
2. **Open it once.** It asks which systems you want: check **iOS**, then **Download & Install**.
3. Close it. You do not need to learn how to use it.

You also need [uv](https://docs.astral.sh/uv/getting-started/installation/) and [Node.js](https://nodejs.org), like for
a computer app.

**Check it**, in a terminal:

```sh
uvx pytauri-next-cli info
```

At the end, you must see a `✔` before iOS:

```text
[✔] iOS
    ✔ Xcode 26.0.1
    - no simulator is open: `ios dev` opens one
```

## 2. Create the project

You already have one? Go to its folder, and to the next step. Otherwise:

```sh
uvx pytauri-next-cli new water -m npm -t vanilla-ts --identifier com.example.water -y
cd water
npm install
uv sync
```

`com.example.water` is the unique name of your app in the world. For a real app, use a site or a name of yours, like
`com.ada-lovelace.water`. It can never change once the app is published.

::: details A project made before the version 0.9.13?
Update PyTauri, then add three lines to `pyproject.toml`: they say where the packages for iOS are.

```sh
uv sync --upgrade-package pytauri-next-wheel --upgrade-package pytauri-next-cli
```

```toml
[tool.pytauri-next.ios]
index-urls = ["https://pypi.flet.dev"]
```
:::

## 3. Run it

```sh
uv run pytauri-next ios dev
```

The first time takes a few minutes: it downloads Python for iOS, and starts the simulator. The next times, some seconds.
At the end you see:

```text
[pytauri-next] started com.example.water on iPhone 17
[pytauri-next] r: restart the app   q: quit   h: help   b: build the app again
```

An iPhone is on your screen, with your app and a clock that comes from Python. **Leave this terminal open.**

## 4. Change something

Open `src-python/water/__init__.py` and `src/main.ts` in your editor. Change a text, save: the app changes in a second,
without losing where you were. It is the [same as on Android](android-dev.md):

| You change | What happens |
| --- | --- |
| the page | it is updated at once |
| the Python code | hot reload: the app goes on, with its values |
| `app.toml`, or a package (`uv add`) | the app starts again |
| a file `.swift` | the app is built again: about 20 seconds |

An error? The screen turns red, and says which line. Fix it and save.

The tutorial [Your First Android App](android-first-app.md#_3-write-the-python-code) makes a real app, step by step. Its
Python code and its page work here **without any change**: use `ios dev` where it says `android dev`.

## Which iPhone?

`ios dev` uses the simulator that is open, else it opens the most recent iPhone. To choose:

```sh
uv run pytauri-next ios dev --device "iPhone 16e"
uv run pytauri-next ios dev --device "iPad mini (A17 Pro)"
```

A wrong name gives the list. More models and older systems: Xcode → **Window → Devices and Simulators**.

Look at your app on a small iPhone, on an iPad, and in dark mode (**Features → Toggle Appearance** in the simulator).

## The folder `src-ios`

It is made the first time. **Add it to git**, but do not write in `src-ios/.pytauri/`: it is made again each time.

| You want to | Where |
| --- | --- |
| change the name, the version, the icon | [`app.toml`](android-customize.md), like for the computer |
| turn the screen, hide the bar at the top | [`pyproject.toml`](#settings) |
| add a key to `Info.plist` | `src-ios/App/Info.plist`: it wins over all the rest |
| say which data your app collects | `src-ios/App/PrivacyInfo.xcprivacy` |
| add Swift files | `src-ios/App/`, or a [plugin](ios-swift.md) |
| open the project in Xcode | `open src-ios/App.xcodeproj`, after `ios run` |

## Settings

```toml
# pyproject.toml
[tool.pytauri-next.ios]
index-urls = ["https://pypi.flet.dev"]  # packages made for iOS
orientation = "portrait"                # or "landscape"; "auto" follows the phone
fullscreen = true                       # without the bar at the top (games)
team = "ABCDE12345"                     # who signs the app: only for a real iPhone
exclude = ["numpy/f2py"]                # files of the packages to leave out
```

## The page and the edges of the screen

By default, the page is between the camera at the top and the bar at the bottom. To draw under them, tell it to the page,
and leave room in the CSS:

```html
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover" />
```

```css
body {
  padding: env(safe-area-inset-top) 0 env(safe-area-inset-bottom);
}
```

::: tip The page zooms when I touch a field?
Safari does that when the text of a field is smaller than 16 px. Write `input { font-size: 16px }`.
:::

Next: [Phone Features](phone.md), then [On a Real iPhone](ios-publish.md).
