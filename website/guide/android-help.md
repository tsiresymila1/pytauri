# Help with Android

First, always:

```sh
uv run pytauri-next info
```

The **Android** part says what is missing. Then look for your message here (Ctrl+F).

## The phone is not found

**`no device: plug a phone with USB debugging, or start an emulator`**

1. Is the phone unlocked? Is there a question on its screen? Answer **Allow**.
2. Is **USB debugging** still on? Some phones turn it off after an update.
3. Pull down the notifications of the phone, touch "Charging this device via USB", and choose **File transfer**.
4. Try another cable: many only charge.
5. On **Windows**, some brands need [their driver](https://developer.android.com/studio/run/oem-usb).
6. On **Linux**: `sudo apt install android-sdk-platform-tools-common`, then plug the phone again.
7. In Developer options, **Revoke USB debugging authorizations**, then plug it again.

**`several devices: ... Choose one with --device`**

Add `--device` and one of the names of the message. Or turn off the emulator.

## The build fails

**`no Android SDK in ...`**

Open Android Studio once and finish its assistant. If the SDK is elsewhere (Android Studio → Settings → Languages &
Frameworks → Android SDK shows its path), set the variable `ANDROID_HOME` to it.

**`Failed to install the following Android SDK packages as some licences have not been accepted`**

In Android Studio, open **Settings → Languages & Frameworks → Android SDK**, check the newest **Android** in the list, then
**Apply** and **Accept**.

**`... is not on PyPI for Android`**, or **`could not install the dependencies for Android`**

A package has no Android version. See [Python Packages](android-packages.md).

**`the app needs pytauri-next-wheel 0.9.19 or later`**

Your project is older. In `pyproject.toml`, write `"pytauri-next-wheel >= 0.9.19"` in `dependencies`, then run `uv sync`.

**`Received status code 429`**, or **`Could not resolve ...`**

The site of the Android libraries is busy, or your connection was cut. Wait some minutes, and try again.

**`No space left on device`**

Free some GB. The folder `.cache/pytauri-android` of your home folder can be deleted: it is downloaded again.

**The first build is very long**

It is normal: it downloads several hundred MB. The next ones take less than a minute.

**`... does not exist for Android`**

A package of your app was never made for phones. Replace it, or keep it for the computer in `pyproject.toml`, and import it
only there:

```toml
dependencies = ["ifcopenshell >= 0.8 ; sys_platform != 'android'"]
```

## The app does not install

**`... is installed, signed with another key`**

The phone has a version of your app that comes from elsewhere: another computer, Google Play... Android refuses to replace it.
Remove it from the phone. **Its data is deleted.**

**`the device is full`**

Remove some apps or videos. On an emulator, remove the apps of your previous tries.

**`the phone refused the app`** (Xiaomi, Redmi, Poco)

Turn on **Install via USB** in Developer options, and accept on the phone.

## The app opens, but...

**A dialog says that it stopped because of an error**

Python failed. Run `uv run pytauri-next android dev`: the terminal shows the error, with the file and the line.

**My dark theme leaves the bars white**

The bars follow the theme of the phone. With a button of your own, [call `setBars()`](android-customize.md#while-the-app-runs).

**The page is white**

Look at the terminal: an error of the page is written there. Often, the [security policy](security.md) of `app.toml` blocks a
site: add it to `csp`.

**Everything is very small**

`index.html` has lost its [viewport line](android-customize.md#the-size-of-the-page).

**`add [plugins.device] to app.toml`**

You use a [feature](phone.md) that is not turned on. Add the line, and wait for the new APK.

**It works on the computer, not on the phone**

- A path like `C:\...` or `/Users/...` does not exist there. Use
  [`data_dir()`](android-background.md#they-do-not-share-your-variables) for your files.
- Your computer is not `localhost` for the phone. To call a server of yours, use its address on the network, like
  `http://192.168.1.20:8000`, from Python.

**It does not reach a device of my Wi-Fi (Android 17)**

Since Android 17, an app has to ask before it speaks to the local network: a printer, a server on your computer. The
requests wait, then fail. Add the permission in `src-android/app/src/main/AndroidManifest.xml`, next to `INTERNET`:

```xml
<uses-permission android:name="android.permission.ACCESS_LOCAL_NETWORK" />
```

and ask for it before the first request (here with `[plugins.device]` in `app.toml`). Older phones do not have this
permission: go on whatever the answer is.

```python
from pytauri_wheel.android import IS_ANDROID, AndroidPlugin

if IS_ANDROID:
    await AndroidPlugin("pytauri-device").request_permission("android.permission.ACCESS_LOCAL_NETWORK")
```

**My change does not appear**

Press `r` in the terminal. Still not? Press `b`.

**The service or the reminder stops**

The phone saves its battery: see [It stops by itself?](android-background.md#it-stops-by-itself).

**The notifications do not come**

The user refused them: Settings → Apps → your app → Notifications.

## The emulator is slow

It draws without the graphics card. In the Device Manager, edit the phone, then **Additional settings → Graphics
acceleration: Hardware**. On Windows and Linux, check that virtualization is on in the BIOS.

## Start again from zero

These can be deleted, and are made again: `src-android` (if you did not change it), `target`, and `.cache/pytauri-android` in
your home folder. Then `uv run pytauri-next android dev --rebuild`.

## Still stuck?

[Open an issue](https://github.com/tsiresymila1/pytauri/issues) with the output of `uv run pytauri-next info` and the last 30 lines
of the terminal.

## Questions

**Does my app work without internet?** Yes. Python is in it.

**Can people read my code?** Partly: anyone can open an APK. It contains compiled Python, which can be read with some
effort. Keep the secrets on a server.

**And the iPhone?** Not yet.

**Old phones?** Android 7 and later, with a 64-bit processor.

**Can I use React, Vue, Svelte?** Yes, like on the computer.

**Can I sell my app?** Yes. PyTauri is free, under the Apache 2.0 license.
