# Install the Android Tools

You do this once. You need a computer with Windows, macOS or Linux, and about 16 GB of free disk space (8 GB if
you use a real phone and no emulator).

## 1. uv and Node.js

If you already make desktop apps with PyTauri, you have them. Otherwise, follow
[Installation](installation.md), then open a **new** terminal and check:

```sh
uv --version
node --version
```

Each one must answer with a number.

## 2. Android Studio

Android Studio is Google's program to make Android apps. We will not write code in it: it brings the
**Android SDK** and **Java**, that PyTauri uses.

1. Download it from <https://developer.android.com/studio> and install it like any program.
2. **Open it once.** An assistant starts: choose **Standard**, then **Next** until the end, and accept the
   licenses (select each one on the left, then **Accept**).
3. Wait for the end of the download: a few GB.

You can close Android Studio now.

::: tip Nothing else to set
PyTauri finds the SDK and Java of Android Studio by itself. If your SDK is in an unusual folder, set the
variable `ANDROID_HOME` to it.
:::

## 3. A phone, or an emulator

You need one of the two. A **real phone** is faster, and has a camera, a GPS, a vibration. The **emulator** needs
a computer with 16 GB of memory.

:::tabs
== A real phone

**Turn on the developer mode** (it changes nothing else):

1. On the phone, open **Settings → About phone**.
2. Tap **Build number** 7 times. The phone says "You are now a developer!".
3. Go back, open **System → Developer options**, and turn on **USB debugging**.

The names change with the brand:

| Brand | Where to tap 7 times | Also |
|---|---|---|
| Google Pixel | About phone → Build number | |
| Samsung | About phone → Software information → Build number | Developer options are at the end of Settings |
| Xiaomi, Redmi, Poco | About phone → OS version (MIUI version) | Turn on **Install via USB** too |
| Others | About phone → Build number, sometimes in "Version" | Search "developer" in Settings |

**Connect it:**

1. Plug the phone with a USB cable. Some cables only charge: if nothing happens, try another one.
2. The phone asks **Allow USB debugging?** Check **Always allow from this computer**, then **Allow**.

**Without a cable** (Android 11 or later, same Wi-Fi): in Developer options, turn on **Wireless debugging**.
In Android Studio, open **Device Manager**, click **Pair Devices Using Wi-Fi**, and scan the code with the
phone (Wireless debugging → Pair device with QR code).

== The emulator

1. Open Android Studio. On the welcome screen, click **More Actions → Virtual Device Manager**.
2. The list may already have a phone. If not, click **+ → Create Virtual Device**, choose a **Pixel**, then
   **Next**, take the recommended system image (a download of 1 to 2 GB), and **Finish**.
3. Click the ▶ of the phone to start it. Leave it open while you work.

On Windows, if the emulator asks for it, turn on virtualization in the BIOS.
:::

## 4. Check

In any folder:

```sh
uvx pytauri-next-cli info
```

Look at the **Android** part. This is what you want, with your own phone:

```text
[✔] Android
    ✔ SDK: /Users/ada/Library/Android/sdk
    ✔ Java 21: /Applications/Android Studio.app/Contents/jbr/Contents/Home
    ✔ device: Pixel_6 (24021FDA)
```

| You see | Do this |
| --- | --- |
| `no Android SDK in ...` | Open Android Studio once, and finish its assistant |
| `no Java 17 or later` | Install Android Studio in its usual place, or set `JAVA_HOME` |
| `no phone nor emulator is connected` | Start the emulator, or plug the phone; see [Help](android-help.md#the-phone-is-not-found) |
| `accept this computer on the screen of the phone` | Unlock the phone, and answer **Allow** |

All good? **[Make your first Android app →](android-first-app.md)**
