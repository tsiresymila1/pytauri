# Try It with PyTauri Go

**PyTauri Go** is an app for your Android phone. Install it once, and it opens your projects: you scan a code, and
your app is there. No Android Studio, no cable, no APK to build.

::: warning Experimental
PyTauri Go is new, and needs `pytauri-next-cli` 0.9.16 or later (`uv add --dev "pytauri-next-cli>=0.9.16"`). It was
tested on a Pixel 6 with Android 17, from a Mac.
:::

## 1. Install PyTauri Go

On the phone, open this link and accept the installation:

**[Download PyTauri Go 0.1.1](https://github.com/tsiresymila1/pytauri/releases/download/demo/pytauri-go/v0.1.1/PyTauri.Go_0.1.1_aarch64.apk)** (APK, 21 MB)

Already installed? The new version replaces it, and keeps your list of apps.

It is not on Google Play, so Android asks if your browser may install apps: say yes.

## 2. Start your app

On your computer, in the folder of your project:

```sh
uv run pytauri-next go
```

A QR code appears in the terminal.

## 3. Scan the code

The phone and the computer must be on the **same Wi-Fi**. In PyTauri Go, tap **Scan QR code**. The first time, Android
asks for the camera and for the devices of your network: accept both.

Your app opens. The first time may take a minute: your computer downloads the packages for Android.

## Then, change something

Save a file, and the phone follows, as with [`android dev`](android-dev.md#what-happens-when-you-save): the page, the
Python code, `app.toml`, and new packages, even `numpy` or `pillow`. The text of `print()` is in the terminal. An error
is on the red screen of the phone: correct it and save.

In the terminal, `r` starts the app again and `q` stops. The phone then goes back to PyTauri Go, which remembers your
app in **Recently opened**. To go back without stopping, close the app from the recent apps, and open PyTauri Go again.

## The phone does not connect

- **The terminal says that the firewall stops the phones.** Do what it says. On a Mac, the official
  [Node.js](https://nodejs.org) avoids the question; the one of Homebrew does not.
- **The Wi-Fi of a hotel, a school or a company** often keeps the devices apart. Use a cable, or share the connection
  of your phone with the computer.
- **You refused the network.** On the phone: **Settings → Apps → PyTauri Go → Permissions → Nearby devices**.
- **A VPN on the computer** changes its address. Give the one of the Wi-Fi: `uv run pytauri-next go --host 192.168.1.20`.

### With a cable

```sh
uv run pytauri-next go --usb
```

PyTauri Go opens by itself on the phone: tap **Connect**. It needs
[USB debugging](android-install.md#_3-a-phone-or-an-emulator), and `adb`: it comes with Android Studio, or alone in the
[Platform Tools](https://developer.android.com/tools/releases/platform-tools).

## PyTauri Go, or `android dev`?

| | PyTauri Go | [`android dev`](android-dev.md) |
| --- | --- | --- |
| To install on the computer | nothing more | Android Studio |
| First start | a scan | a build, about 1 min |
| Notifications, camera, GPS, sensors, background | yes | yes |
| Your own [Kotlin](android-kotlin.md) code | no | yes |
| Your name, icon and permissions | those of PyTauri Go | yours |
| An APK to [share](android-publish.md) | no | `android build` |

Start with PyTauri Go. Install [the tools](android-install.md) when you want your own app on the phone.

::: warning Only on a network that you trust
Your code goes to the phone without encryption. And open only your own projects: they all share the permissions and the
storage of PyTauri Go.
:::
