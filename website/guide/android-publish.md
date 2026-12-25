# Share and Publish

## Give the app to a friend

```sh
uv run pytauri-next android keystore
uv run pytauri-next android build --apk
```

The first command makes [your key](#your-key), once. The second one ends with the path of the file:

```text
[pytauri-next] built .../src-android/app/build/outputs/apk/release/app-release.apk (21 MB)
```

Send this **APK** by a link, by mail, with WhatsApp... On the phone, open it and accept to install an app from this source.

The file is for the phones with a 64-bit ARM processor: nearly all since 2017.

::: warning Google asks who you are
Google is starting to require that the makers of apps are [verified](https://developer.android.com/developer-verification),
also outside Google Play. It began in a few countries in September 2026, and extends to the others in 2027. Look at this page
before you share your app widely.
:::

## Your key

A key **signs** your app: it proves that an update comes from you. `android keystore` puts it in your home folder:

```text
~/.pytauri-next/water.keystore     the key
~/.pytauri-next/water.env          its password
```

(on Windows, `C:\Users\you\.pytauri-next`). `android build` uses it by itself.

::: danger Copy these two files somewhere safe, today
An external disk, a password manager... **Without them, you can no longer update your app.** Never put them in git, never
send them to anyone.
:::

## Publish on Google Play

### 1. Your account

Create it on the [Google Play Console](https://play.google.com/console). Google asks for a payment, once, and checks your
identity: allow some days.

### 2. The file

```sh
uv run pytauri-next android build
```

It makes an **AAB**, the format of Google Play:

```text
[pytauri-next] built .../src-android/app/build/outputs/bundle/release/app-release.aab (39 MB)
```

Each phone downloads less than that: Google sends it only its part.

### 3. The app in the console

1. **Create app**: name, language, app or game, free or paid.
2. Follow the list **Set up your app**: privacy policy (a web page), who it is for, what data you collect. Be exact about the
   [permissions](phone.md) that you turned on.
3. **Store listing**: a short and a long description, an icon of 512 × 512, a picture of 1024 × 500, and at least two
   screenshots. On the emulator, the camera button of its bar makes them.

### 4. Test, then publish

1. In **Testing → Internal testing**, create a release, drop the `.aab` file, and add the e-mail addresses of some friends.
   They install the app from Google Play in some minutes. Start with this.
2. A **personal** account made after November 2023 must then do a closed test: at least
   [12 testers during 14 days in a row](https://support.google.com/googleplay/android-developer/answer/14151465). Ask 15 or 20
   people, some will leave.
3. Then **Production → Create new release**. Google looks at the app before it is public.

::: tip Accept "Play App Signing"
Google then keeps the final key, and yours only proves that you send the file. If you lose it, Google can replace it.
:::

### 5. An update

1. Increase `version` in `app.toml`: `1.0.0` → `1.0.1`.
2. `uv run pytauri-next android build`
3. A new release in the console, with the new file.

## Before you publish

- [ ] The [identifier](android-customize.md#the-identifier) is the good one: it can never change.
- [ ] You tried `android run --release` on a real phone, without the computer.
- [ ] You tried without internet, after a refusal of each permission, and with a big text (Settings → Display).
- [ ] Nothing secret is in the code: anyone can open an APK. A password or an API key belongs on a server.
- [ ] The key and its password are saved in two places.

## With GitHub Actions

Put the two files of the key in the secrets of your project: `ANDROID_KEYSTORE`, the text given by
`base64 -i ~/.pytauri-next/water.keystore`, and `ANDROID_KEY_PASSWORD`, the password written in `water.env`.

```yaml
# .github/workflows/android.yml
name: Android
on:
  push:
    tags: ["v*"]
jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: astral-sh/setup-uv@v6
      - uses: actions/setup-node@v4
        with: { node-version: 22 }
      - uses: actions/setup-java@v4
        with: { distribution: temurin, java-version: 17 }
      - run: sudo apt-get update && sudo apt-get install -y libwebkit2gtk-4.1-0 libgtk-3-0
      - run: npm install && uv sync
      - run: |
          echo "${{ secrets.ANDROID_KEYSTORE }}" | base64 -d > "$RUNNER_TEMP/app.keystore"
          uv run pytauri-next android build
        env:
          PYTAURI_ANDROID_KEYSTORE: ${{ runner.temp }}/app.keystore
          PYTAURI_ANDROID_KEYSTORE_PASSWORD: ${{ secrets.ANDROID_KEY_PASSWORD }}
          PYTAURI_ANDROID_KEY_ALIAS: upload
          PYTAURI_ANDROID_KEY_PASSWORD: ${{ secrets.ANDROID_KEY_PASSWORD }}
      - uses: actions/upload-artifact@v4
        with:
          name: android
          path: src-android/app/build/outputs/bundle/release/*.aab
```
