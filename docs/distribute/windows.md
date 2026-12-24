# Windows

```bash
uv run pytauri-next build             # app folder + NSIS installer (+ .msi with WiX)
uv run pytauri-next build -b app      # app folder only
uv run pytauri-next build -b msi      # .msi only
```

Requirements: Windows, [uv](https://docs.astral.sh/uv/) and, for the installer,
[NSIS](https://nsis.sourceforge.io/Download) (`winget install NSIS.NSIS`; preinstalled on
GitHub's Windows runners). `rcedit`, which sets the `.exe` icon and version, is
downloaded on first use.

## Output

```text
target/bundle/
├── app/My App/
│   ├── My App.exe          # your app (no console window)
│   ├── python.exe          # the embedded Python, for scripts and multiprocessing
│   ├── python312.zip       # the standard library
│   ├── DLLs/, Lib/site-packages/   # your app and its dependencies
│   └── ...
└── nsis/My App_0.1.0_x64-setup.exe
```

[Sidecars](index.md#sidecars) (`bundle.externalBin`) sit next to `My App.exe` as `node.exe`,
signed with the app when signing is set up.

The `app/My App/` folder runs as is: zip it for a portable version.

## Installer

`My App_<version>_<arch>-setup.exe`:

- installs **for the current user**, without administrator rights, into
  `%LOCALAPPDATA%\Programs\My App`;
- adds Start menu and desktop shortcuts;
- registers an uninstaller in *Settings → Apps*;
- offers to start the app at the end.

Silent install, e.g. for IT deployment: `My App_0.1.0_x64-setup.exe /S`.

WebView2 is part of Windows 11 and recent Windows 10. The installer embeds Microsoft's
WebView2 bootstrapper (1.7 MB) and runs it when the runtime is missing; set
`bundle.windows.webviewInstallMode = { type = "skip" }` to leave it out.

## MSI

For IT deployment (Group Policy, Intune...): a **per-machine** installer into
`C:\Program Files\My App`, with a Start menu shortcut, built when
[WiX](https://wixtoolset.org) 6 is installed (`dotnet tool install --global wix --version 6.0.2`;
WiX 7 requires accepting a paid maintenance-fee license).
A newer `.msi` of the same app (same `identifier`) replaces the installed one.

```powershell
msiexec /i "My App_0.1.0_x64_en-US.msi" /qn   # silent install
```

## Configuration

From `app.toml`:

| Key | Used for |
|---|---|
| `productName` | `.exe` name, install folder, shortcuts |
| `version` | `.exe` version, *Apps* list |
| `identifier` | uninstaller registry key |
| `bundle.icon` | the `.ico` becomes the `.exe` and installer icon |

## Code signing

Unsigned apps trigger a SmartScreen warning. `build` signs `My App.exe` and the installer
with `signtool` (from the Windows SDK) when a certificate is configured:

```toml title="app.toml"
[bundle.windows]
certificateThumbprint = "A1B2C3..."              # a certificate of your certificate store
digestAlgorithm = "sha256"
timestampUrl = "http://timestamp.digicert.com"
```

or, in CI, with the certificate itself:

```bash
export WINDOWS_CERTIFICATE="$(base64 -w0 certificate.pfx)"
export WINDOWS_CERTIFICATE_PASSWORD=...
```

Certificates issued since 2023 live in a hardware or cloud key and cannot be exported
as a `.pfx`: give the command that signs one file instead, `%1` being the file. It runs
for the app's `.exe` and for the installer:

```toml title="app.toml"
[bundle.windows]
# Azure Trusted Signing (about $10/month), with its `sign` tool
signCommand = "sign code trusted-signing -tse https://weu.codesigning.azure.net -tsa my-account -tscp my-profile %1"
```

or `signCommand = { cmd = "signtool", args = ["sign", "/fd", "sha256", "/a", "%1"] }`.

## Updates

The installer also installs updates: the updater runs it with `/P` (passive, no
questions), `/R` (restart the app) and `/UPDATE`. See [Updates](updates.md).
