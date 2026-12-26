# PyTauri Go

An app to install once on an Android phone, to try your PyTauri apps there without the Android
SDK, a cable or a build.

[Download the APK](https://github.com/tsiresymila1/pytauri/releases/download/demo/pytauri-go/v0.1.0/PyTauri.Go_0.1.0_aarch64.apk), or read the [guide](https://pytauri-next.vercel.app/guide/android-go).

```sh
uv run pytauri-next go   # in the folder of your app
```

Scan the QR code with PyTauri Go. Your changes appear as you save: the page, the Python code,
and new packages of `pyproject.toml`. The logs of the app are in the terminal, its errors on
both screens. When the command ends, or if you close the app, the phone goes back to the list
of your apps.

The phone and the computer must be on the same network. If its firewall stops the phone, `go`
says so. `--host ADDRESS` chooses the address, for instance `10.0.2.2` for an emulator.

Since Android 17, the phone asks once to let PyTauri Go reach the devices of the Wi-Fi: accept.

Without Wi-Fi, or on one that keeps its devices apart (hotels, companies):

```sh
uv run pytauri-next go --usb   # a phone on a cable, with USB debugging, and adb
```

## What it cannot do

- Run your own Kotlin code: use `pytauri-next android dev`.
- Run an app that needs another version of `pytauri-next-wheel` than its own.
- Keep apps apart: they share the storage and the permissions of PyTauri Go.
- Work on a network that you do not trust: the code is sent over HTTP, without encryption. The
  code in the address only keeps the other devices out.
- Be on Google Play as it is: Play forbids apps that download native libraries (numpy...).

## Build it

```sh
npm install
uv sync
uv run pytauri-next android run            # on the device
uv run pytauri-next android build --apk    # an APK to share
```

## How it works

`pytauri_go/__init__.py` runs either the home page (`home.py`) or the app that was opened, in a
new process: Python starts only once in each. `client.py` speaks to the server of the command,
[`go.py`](../../python/pytauri-next-cli/src/pytauri_next_cli/go.py), and runs the same code as
`android dev`, which sends it with `adb` instead.
