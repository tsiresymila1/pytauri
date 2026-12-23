# Updates

Your app can update itself: it downloads the new version, checks its signature and
installs it. The `updater` plugin does the work; `pytauri-next` creates the keys, signs
the updates and writes the manifest your server hosts.

## 1. Create a signing key

```bash
uv run pytauri-next signer generate
```

It writes `~/.pytauri-next/<project>.key` (secret, encrypted with the password you
choose) and `<project>.key.pub`, and prints the configuration below.

!!! danger "Keep the secret key safe"
    Installed apps only accept updates signed with it. If you lose it, you can't ship
    updates to them anymore; if it leaks, anyone can.

## 2. Configure the app

```toml title="src-python/my_app/app.toml"
[plugins.updater]
pubkey = "dW50cnVzdGVkIGNvbW1lbnQ6IG1pbmlzaWduIHB1YmxpYyBrZXk6..."
endpoints = ["https://github.com/me/my-app/releases/latest/download/latest.json"]

[bundle]
createUpdaterArtifacts = true
```

```toml title="pyproject.toml"
[tool.pytauri-next]
updater-url = "https://github.com/me/my-app/releases/latest/download"
```

`endpoints` may contain `{{target}}` (e.g. `darwin-aarch64`), `{{arch}}` and
`{{current_version}}` to serve a different manifest per platform or version.

Enable the plugins: `uv run pytauri-next add updater` (and `add process` to restart the
app after an update).

## 3. Check for updates in the app

```ts
import { checkForUpdate } from "pytauri-next/updater";

const update = await checkForUpdate(); // null: up to date, offline or no release yet
if (update && confirm(`Install version ${update.version}?\n\n${update.notes ?? ""}`)) {
  // downloads, checks the signature, installs, then restarts the app
  await update.install((percent) => console.log(`${percent ?? "?"} %`));
}
```

Or download in the background while the user works, and offer a restart when it is
ready (the Video Downloader example does this):

```ts
const update = await checkForUpdate();
if (update) {
  await update.download(); // no restart yet
  showBanner(`Version ${update.version} is ready`, update.notes, () => update.restart());
}
```

`update.restart()` installs what `download()` fetched and restarts the app. For full
control, `check()` from the same module gives the underlying update object.

## 4. Build and publish

```bash
export PYTAURI_NEXT_SIGNING_PRIVATE_KEY=~/.pytauri-next/my-app.key   # or the key itself
export PYTAURI_NEXT_SIGNING_PRIVATE_KEY_PASSWORD=...
export PYTAURI_NEXT_UPDATER_NOTES="What's new in this version"        # optional
uv run pytauri-next build
```

The release notes (`update.notes`) are `PYTAURI_NEXT_UPDATER_NOTES` when set, otherwise
the version's section of the project's `CHANGELOG.md` (`## [1.2.0]`, as in
[Keep a Changelog](https://keepachangelog.com)).

Besides the bundles, `target/bundle/` then holds the signed update payload and
`latest.json`:

| OS | Update payload |
|---|---|
| macOS | `macos/My App.app.tar.gz` (+ `.sig`) |
| Linux | `appimage/my-app_1.0.0_x86_64.AppImage` (+ `.sig`); the `.deb` too, as `linux-x86_64-deb` |
| Windows | `nsis/My App_1.0.0_x64-setup.exe` (+ `.sig`) |

```json title="target/bundle/latest.json"
{
  "version": "1.0.0",
  "notes": "What's new in this version",
  "pub_date": "2026-12-22T17:52:03+00:00",
  "platforms": {
    "darwin-aarch64": {
      "signature": "dW50cnVzdGVkIGNvbW1lbnQ6IHNpZ25hdHVyZSBmcm9t...",
      "url": "https://github.com/me/my-app/releases/latest/download/My%20App.app.tar.gz"
    }
  }
}
```

Each OS writes its own platform: when you build on several machines (see the
[GitHub Actions example](index.md#build-on-every-os-with-github-actions)), merge their
`platforms` into one `latest.json`, then upload it with the payloads (e.g. to a GitHub
release).

Apps installed from the `.deb` update with the `.deb`: they check with
`check({ target: "linux-x86_64-deb" })` (an app knows it runs from the `.deb` when
`sys.executable` starts with `/usr/lib/`).

Apps compare `version` with their own (`version` of `app.toml`) and update when it is
newer.

## Sign a file by hand

```bash
uv run pytauri-next signer sign my-file.tar.gz -k ~/.pytauri-next/my-app.key
```

Keys from other minisign-compatible tools work as well.
