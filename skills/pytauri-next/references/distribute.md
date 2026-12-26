# Distribute

## Contents

- Build outputs per OS
- Icons
- Code signing (macOS, Windows)
- Auto-updates
- CI for all three OSes
- Publishing the wheel

## Build

```bash
uv run pytauri-next build                # frontend → target/wheels/ → target/bundle/
uv run pytauri-next build -b dmg         # only some bundles
uv run pytauri-next build --no-bundle    # wheel + sdist only
uv run pytauri-next bundle               # bundles again from the last wheel
```

| OS | `-b` values | Output in `target/bundle/` | Extra tools |
|---|---|---|---|
| macOS | `app,dmg` | `macos/My App.app`, `macos/My App_0.1.0.dmg` | none |
| Linux | `deb,appimage,rpm` | `deb/*.deb`, `appimage/*.AppImage`, `rpm/*.rpm` | `rpmbuild` for rpm; appimagetool auto-downloaded |
| Windows | `app,nsis,msi` | `app/My App/My App.exe`, `nsis/*-setup.exe`, `msi/*.msi` | NSIS (`winget install NSIS.NSIS`), WiX 6 for msi |

- Bundles embed a trimmed Python (bytecode only, zipped stdlib): users install nothing.
  A new project is ~49 MB installed on macOS (~19 MB `.dmg`).
- A machine builds only its own OS's bundles (no cross-compiling): use CI.
- Linux: build on the oldest distro to support; the runtime needs glibc ≥ 2.35
  (Ubuntu 22.04+).
- `uv run pytauri-next info` checks the build tools of the current OS; run it first when
  a build fails.

## Icons

```bash
uv run pytauri-next icon my-logo.png    # square, 1024×1024 PNG recommended
```

Writes `icons/` next to `app.toml` (PNGs, `icon.ico`, `icon.icns`). Keep `bundle.icon` in
`app.toml` listing them.

## Code signing

Unsigned apps work locally but are blocked or warned about elsewhere (Gatekeeper,
SmartScreen). `build` signs automatically when credentials are set:

macOS (Developer ID + notarization):

```bash
export APPLE_SIGNING_IDENTITY="Developer ID Application: Your Name (TEAMID)"
export APPLE_ID=you@example.com APPLE_PASSWORD=app-specific-password APPLE_TEAM_ID=TEAMID
# or API key: APPLE_API_KEY, APPLE_API_ISSUER, APPLE_API_KEY_PATH
# CI: APPLE_CERTIFICATE (base64 .p12) + APPLE_CERTIFICATE_PASSWORD
```

Windows (signtool):

```bash
export WINDOWS_CERTIFICATE="$(base64 -w0 certificate.pfx)" WINDOWS_CERTIFICATE_PASSWORD=...
# or in app.toml: [bundle.windows] certificateThumbprint = "..." (cert store)
# or a key in a cloud HSM (Azure Trusted Signing...): [bundle.windows] signCommand = "sign code ... %1"
```

Never write certificates, passwords or private keys into the repo; use environment
variables or CI secrets.

## Auto-updates

1. Key pair: `uv run pytauri-next signer generate` → `~/.pytauri-next/<project>.key`
   (+ `.pub`). The secret key must stay private and must not be lost: installed apps only
   accept updates signed with it.
2. Config:

   ```toml
   # app.toml
   [plugins.updater]
   pubkey = "<content of the .key.pub>"
   endpoints = ["https://github.com/me/my-app/releases/latest/download/latest.json"]
   [plugins.process]            # to relaunch after installing
   [bundle]
   createUpdaterArtifacts = true
   ```

   ```toml
   # pyproject.toml
   [tool.pytauri-next]
   updater-url = "https://github.com/me/my-app/releases/latest/download"
   ```

3. In the app:

   ```ts
   import { checkForUpdate } from "pytauri-next/updater";
   const update = await checkForUpdate();     // null if up to date / offline
   if (update && confirm(`Install ${update.version}?`)) await update.install((p) => setPct(p));
   // or in the background: await update.download(); later: await update.restart();
   // update.notes: PYTAURI_NEXT_UPDATER_NOTES, else the version's section of CHANGELOG.md
   ```

4. Release: bump `version` in `app.toml`, then

   ```bash
   export PYTAURI_NEXT_SIGNING_PRIVATE_KEY=~/.pytauri-next/my-app.key
   export PYTAURI_NEXT_SIGNING_PRIVATE_KEY_PASSWORD=...
   uv run pytauri-next build
   ```

   Upload the payloads (`.app.tar.gz`, `.AppImage`, `-setup.exe` with their `.sig`) and
   `target/bundle/latest.json`. When building on several OSes, merge the `platforms` of
   each `latest.json` into one.

## CI (GitHub Actions, one runner per OS)

```yaml
on: { push: { tags: ["v*"] } }
jobs:
  build:
    strategy:
      matrix: { os: [macos-latest, ubuntu-22.04, windows-latest] }
    runs-on: ${{ matrix.os }}
    steps:
      - uses: actions/checkout@v4
      - uses: astral-sh/setup-uv@v6
      - uses: actions/setup-node@v4
        with: { node-version: 22 }
      - if: runner.os == 'Linux'
        run: sudo apt-get update && sudo apt-get install -y libwebkit2gtk-4.1-0 libgtk-3-0
      - run: npm install && uv sync && uv run pytauri-next build
      - uses: actions/upload-artifact@v4
        with: { name: "bundles-${{ matrix.os }}", path: target/bundle/ }
```

NSIS is preinstalled on GitHub's Windows runners. Pass signing secrets as `env:`.

## Publishing the wheel

`target/wheels/*.whl` is a normal package (depends on `pytauri-next-wheel`, which brings
the platform binary): `uv publish`, then users run `uvx my-app` or `pipx install my-app`.

## Sidecars

Ship a binary your app runs (a compiled Node.js script, `ffmpeg`...) the way Tauri does,
with `bundle.externalBin` in `app.toml`:

```toml
[bundle]
externalBin = ["binaries/node", "binaries/ffmpeg"]
```

Each entry needs one file per platform, named with the Rust target triple (`rustc -Vv`,
`host:`), next to `app.toml`:

```text
binaries/node-aarch64-apple-darwin
binaries/node-x86_64-pc-windows-msvc.exe
binaries/node-x86_64-unknown-linux-gnu
```

`bundle` copies it next to the app's executable without the triple (`node`, `node.exe`)
and signs it (macOS, Windows). It is not stripped or modified. A missing file stops the
build and names the file to add. `pytauri-next dev` links the same files, so the code is
the same in dev and in a bundle. On macOS a sidecar must be a Mach-O binary (not a
script): turn a Node script into one with `bun build --compile` or `@yao-pkg/pkg`.

From Python:

```python
import subprocess

from pytauri_wheel import sidecar_path

subprocess.run([sidecar_path("binaries/ffmpeg"), "-i", src, dst], check=True)
```

From the frontend, enable the shell plugin (`[plugins.shell]` in `app.toml`) and allow the
sidecar in a capability, like in Tauri: nothing is allowed by default, and `args` lists
what it may receive (`true` for anything, or fixed values and `{ validator = "regex" }`).
Keep scoped permissions in a `.json` capability (`pytauri-next capability grant/revoke`
keep them intact):

```json title="capabilities/sidecar.json"
{
  "identifier": "sidecar",
  "windows": ["main"],
  "permissions": [
    {
      "identifier": "shell:allow-execute",
      "allow": [{ "name": "binaries/node", "sidecar": true, "args": ["script.js", { "validator": "\\S+" }] }]
    }
  ]
}
```

```ts
import { Command } from "pytauri-next/shell";

const out = await Command.sidecar("binaries/node", ["script.js", "x"]).execute();
```

Use `shell:allow-spawn` the same way for `spawn()` (long-running sidecars, streamed output).

Under `dev`, the sidecar sits next to the dev executable (the dev `.app` on macOS, the
venv's `python` elsewhere): `sidecar_path()` always finds it, and `Command.sidecar` does
where the process reports that folder as its executable's.
