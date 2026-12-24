# macOS

```bash
uv run pytauri-next build           # .app + .dmg
uv run pytauri-next build -b app    # .app only
```

Requirements: macOS and [uv](https://docs.astral.sh/uv/). Nothing is compiled: no Rust,
no C compiler.

## What it does

1. Builds the frontend, then the wheel (`target/wheels/`).
2. Fetches a relocatable [python-build-standalone](https://github.com/astral-sh/python-build-standalone)
   Python with uv (version: `[tool.pytauri-next] python`, default the current one).
3. Creates `<productName>.app` and installs your wheel and its dependencies into it.
4. Slims it down: bytecode only (no `.py` sources), test suites and `tkinter` removed,
   standard library zipped, binaries stripped.
5. Copies the [sidecars](index.md#sidecars) next to the executable and signs them.
6. Writes `Info.plist` from `app.toml`, converts the icon to `.icns`, signs it
   (ad hoc).
7. Creates a compressed (lzma) drag-and-drop `.dmg` with an `Applications` shortcut.

```text
target/bundle/macos/
├── My App.app/
│   └── Contents/
│       ├── Info.plist
│       ├── MacOS/My App          # the Python executable
│       ├── MacOS/node            # a sidecar (`bundle.externalBin`), signed
│       ├── lib/libpython3.X.dylib
│       ├── lib/python3X.zip      # the standard library
│       ├── lib/python3.X/site-packages/   # your app + dependencies
│       └── Resources/icon.icns
└── My App_0.1.0.dmg
```

## Configuration

From `app.toml`:

| Key | `Info.plist` |
|---|---|
| `productName` | `CFBundleName`, `CFBundleDisplayName`, executable name |
| `version` | `CFBundleShortVersionString`, `CFBundleVersion` |
| `identifier` | `CFBundleIdentifier` |
| `bundle.icon` | `icon.icns` (an `.icns`, or made from the largest `.png`) |
| `bundle.macOS.minimumSystemVersion` | `LSMinimumSystemVersion` (default `11.0`) |

## Signing and notarization

Without configuration the app is signed **ad hoc**: enough to run on your Mac, but
Gatekeeper blocks it on other Macs. To distribute it, `build` signs it with your
*Developer ID Application* certificate and notarizes it when these are set:

```bash
# the identity, as listed by `security find-identity -v -p codesigning`
export APPLE_SIGNING_IDENTITY="Developer ID Application: Your Name (TEAMID)"

# notarization: an app-specific password...
export APPLE_ID=you@example.com APPLE_PASSWORD=abcd-efgh-ijkl-mnop APPLE_TEAM_ID=TEAMID
# ...or an App Store Connect API key
export APPLE_API_KEY=KEYID APPLE_API_ISSUER=issuer-uuid APPLE_API_KEY_PATH=~/AuthKey_KEYID.p8

uv run pytauri-next build
```

`build` then:

1. signs every binary inside the app, then the app itself, with the **hardened runtime**
   and the entitlements an embedded Python needs
   (`com.apple.security.cs.disable-library-validation`,
   `com.apple.security.cs.allow-unsigned-executable-memory`);
2. sends the app to Apple's notary service, waits for it and staples the ticket;
3. signs the `.dmg`.

| Setting | |
|---|---|
| `bundle.macOS.signingIdentity` in `app.toml` | instead of `APPLE_SIGNING_IDENTITY` |
| `bundle.macOS.entitlements` | your own entitlements `.plist`, relative to `app.toml` |
| `APPLE_CERTIFICATE`, `APPLE_CERTIFICATE_PASSWORD` | the certificate as a base64 `.p12`, imported into a temporary keychain (CI) |

Export the `.p12` from *Keychain Access* (*My Certificates* → your Developer ID →
*Export*), then `base64 -i certificate.p12 | pbcopy` and store it as a CI secret.

## Size

A minimal app is roughly the size of the Python runtime plus `pytauri-next-wheel`: no
browser engine is shipped, the system WKWebView is used. Keep it small by trimming
dependencies: every package in `[project.dependencies]` is installed in the bundle.

