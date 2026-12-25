# On a Real iPhone, Then the App Store

The simulator needs nothing. A real iPhone only accepts an app that is **signed**: Apple wants to know who made it.

## On your own iPhone

An Apple account is enough, without paying. The app then works for 7 days: run the command again after that.

**1. Give your account to Xcode.** Xcode → **Settings → Accounts → +** → **Apple ID**. Then select your name →
**Manage Certificates → + → Apple Development**.

**2. Prepare the iPhone.** Plug it, and accept the Mac on its screen. Then **Settings → Privacy & Security → Developer
Mode**: turn it on. It restarts.

**3. Run the app** with the name of your iPhone (**Settings → General → About → Name**):

```sh
uv run pytauri-next ios run --device "Ada's iPhone"
```

The first time, the iPhone does not trust you yet: **Settings → General → VPN & Device Management** → your name →
**Trust**.

`ios dev --device "Ada's iPhone"` also works, with hot reload. The iPhone and the Mac must be on the same Wi-Fi, and the
iPhone asks if the app may see the local network: accept.

::: details "several teams can sign the app"
Your Mac knows several accounts, for example yours and the one of your company. The message lists them: copy the right
line in `pyproject.toml`.

```toml
[tool.pytauri-next.ios]
team = "ABCDE12345"
```
:::

## Before you publish

- [ ] the **identifier** in `app.toml` is yours: it can never change;
- [ ] the **version** is higher than the last one;
- [ ] an [icon](android-customize.md#the-icon) of 1024 × 1024;
- [ ] each permission has [a sentence](phone.md#on-an-iphone-say-why) that says what the user gets;
- [ ] `src-ios/App/PrivacyInfo.xcprivacy` says which data your app collects, if it does;
- [ ] you used the app with `ios run --release`.

## The App Store

You need the [Apple Developer Program](https://developer.apple.com/programs/): 99 $ a year.

**1. Create the app** on [App Store Connect](https://appstoreconnect.apple.com): **Apps → +**, with the identifier of
`app.toml`. If it is not in the list, [register it](https://developer.apple.com/account/resources/identifiers/list) first.

**2. Make the file:**

```sh
uv run pytauri-next ios build
```

```text
[pytauri-next] built target/ios/ipa/App.ipa
```

**3. Send it** with [Transporter](https://apps.apple.com/app/transporter/id1450874784), a free app of Apple: drop the
file in its window.

**4.** After some minutes, the build is on App Store Connect. Add the pictures, the description and the price, then
**Submit for Review**. A person at Apple tries your app, in one to three days.

### What Apple refuses

- **An app that is only a web site.** Yours must do something on the phone.
- **A permission without a reason**: "To use the camera" is not enough; say "To scan the bar code of a product".
- **A login without a test account**: give one in the notes for the review.
- **An app that downloads code**, Python included.

## Give it to some people

- **TestFlight**: once a build is on App Store Connect, invite up to 10 000 people with a link. They install Apple's
  TestFlight app. It is the simplest.
- **Without TestFlight**: `ios build --method release-testing` makes an `.ipa` for iPhones that you have registered in
  your Apple account, 100 at most.

There is no file that you can send to anyone, like the APK of Android.

## A new version

Change `version` in `app.toml`, then steps 2 to 4. To send the same version again, after a refusal, give another number
to the build:

```toml
# app.toml
[bundle.ios]
bundleVersion = "1.2.0.1"
```

## On GitHub

The runners `macos-15` have Xcode. In the simulator, nothing is needed: `ios build --simulator` checks that the app
builds. To sign, put the team in the variable `PYTAURI_IOS_TEAM`, and the certificate in the keychain of the runner with
[apple-actions/import-codesign-certs](https://github.com/Apple-Actions/import-codesign-certs).
