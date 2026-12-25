"""iOS: the Xcode project of an app without Rust, and the simulators and iPhones it runs on.

`src-ios/` belongs to the app; `src-ios/.pytauri/` is written again by each build. The native
side comes compiled in the iOS wheels of `pytauri-next-wheel` (`crates/ios-host`): only Xcode
is needed.
"""

from __future__ import annotations

import hashlib
import json
import os
import plistlib
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
from contextlib import suppress
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

if sys.version_info >= (3, 11):
    import tomllib
else:
    import tomli as tomllib  # pyright: ignore[reportMissingImports]

from pytauri_next_cli import _android_python as phone
from pytauri_next_cli import _ios_python as python
from pytauri_next_cli import android
from pytauri_next_cli._ios_python import SLICES, IosError, Settings, Slice

__all__ = ["IosError"]

HOST_DIR = "src-ios"
GENERATED = ".pytauri"
TEMPLATE = Path(__file__).parent / "templates" / "ios-project"


def check_xcode() -> str:
    """The version of Xcode; an error that says what to do without it."""
    if sys.platform != "darwin":
        raise IosError("iOS apps are only built on a Mac, with Xcode")
    found = subprocess.run(
        ["xcodebuild", "-version"], capture_output=True, text=True, check=False
    )
    match = re.search(r"Xcode (\d+)(\S*)", found.stdout)
    if match is None:
        raise IosError(
            "Xcode is needed: install it from the App Store, open it once, then run "
            "`sudo xcode-select -s /Applications/Xcode.app`"
        )
    if int(match[1]) < 16:
        raise IosError(f"Xcode 16 or later is needed, not {match[0]}")
    return match[0]


def report() -> list[str]:
    """For `pytauri-next info`: what building for iOS needs."""
    if sys.platform != "darwin":
        return ["[-] iOS (only on a Mac)"]
    try:
        lines = [f"    ✔ {check_xcode()}"]
    except IosError as e:
        return ["[✗] iOS (only to make iPhone apps)", f"    ✗ {e}"]
    booted = [s for s in simulators() if s.booted]
    lines += [f"    ✔ simulator: {s.label} ({s.udid})" for s in booted]
    if not simulators():
        lines.append("    ✗ no simulator: Xcode > Settings > Components > iOS")
    elif not booted:
        lines.append("    - no simulator is open: `ios dev` opens one")
    return ["[✔] iOS", *lines]


# --- plugins in Swift -------------------------------------------------------------


@dataclass(frozen=True)
class SwiftPlugin:
    """A Swift plugin: `ios/plugin.toml` in a Python package, next to its `.swift`."""

    name: str
    """For `pytauri_wheel.mobile.MobilePlugin(name)`."""
    class_name: str
    sources: list[Path]
    info: dict[str, Any]
    """Added to `Info.plist`."""


def find_native(site: Path, config: dict[str, Any]) -> list[SwiftPlugin]:
    """The Swift plugins of the packages in `site`.

    Those with `enabled-by = "x"` only if `app.toml` (`config`) has `[plugins.x]`: an app
    does not say that it uses what it does not. `reason`, in this table, is shown to the
    user by iOS when it asks for a permission: it replaces the text of `Info.plist`.
    """
    tables: dict[str, Any] = config.get("plugins", {})
    found: dict[str, SwiftPlugin] = {}
    for path in sorted(site.glob("**/ios/plugin.toml")):
        data = tomllib.loads(path.read_text("utf-8"))
        unknown = sorted(set(data) - {"name", "class", "enabled-by", "info"})
        if unknown:
            raise IosError(f"{path}: unknown settings {unknown}")
        name, class_name = str(data.get("name", "")), str(data.get("class", ""))
        # they are written in a Swift file
        if not re.fullmatch(r"[a-z][a-z0-9-]*", name):
            raise IosError(f"{path}: `name` is missing or invalid")
        if not re.fullmatch(r"[A-Za-z_]\w*", class_name, re.ASCII):
            raise IosError(f"{path}: `class` is missing or invalid")
        table = data.get("enabled-by")
        if table is not None and table not in tables:
            continue
        options = tables.get(str(table)) or {}
        sources = sorted(path.parent.rglob("*.swift"))
        if not sources:
            raise IosError(f"{path}: no Swift file next to it")
        if name in found:
            raise IosError(f"two iOS plugins are named `{name}`: {path}")
        info = dict(data.get("info", {}))
        if reason := options.get("reason"):
            info.update({k: reason for k in info if k.endswith("UsageDescription")})
        if "UIBackgroundModes" in info:  # `[plugins.background] service_type`
            kind = options.get("service_type", "dataSync")
            modes = {"location": "location", "mediaPlayback": "audio"}
            info["UIBackgroundModes"] = [
                *info["UIBackgroundModes"],
                *([modes[kind]] if kind in modes else []),
            ]
        found[name] = SwiftPlugin(name, class_name, sources, info)
    return list(found.values())


# --- the project ------------------------------------------------------------------


def info_plist(
    config: dict[str, Any], plugins: list[SwiftPlugin], options: Settings, own: Path
) -> dict[str, Any]:
    """`Info.plist`: from `app.toml`, the plugins, then the `own` one of the app."""
    names = python.ORIENTATIONS[options.orientation]
    orientations = [f"UIInterfaceOrientation{n}" for n in names]
    info: dict[str, Any] = {
        "CFBundleDevelopmentRegion": "en",
        "CFBundleDisplayName": str(config.get("productName", "App")),
        "CFBundleExecutable": "$(EXECUTABLE_NAME)",
        "CFBundleIdentifier": "$(PRODUCT_BUNDLE_IDENTIFIER)",
        "CFBundleInfoDictionaryVersion": "6.0",
        "CFBundleName": "$(PRODUCT_NAME)",
        "CFBundlePackageType": "APPL",
        "CFBundleShortVersionString": "$(MARKETING_VERSION)",
        "CFBundleVersion": "$(CURRENT_PROJECT_VERSION)",
        "LSRequiresIPhoneOS": True,
        "UILaunchScreen": {},
        "UIRequiredDeviceCapabilities": ["arm64"],
        "UISupportedInterfaceOrientations": orientations,
        "UISupportedInterfaceOrientations~ipad": (
            [*orientations, "UIInterfaceOrientationPortraitUpsideDown"]
            if options.orientation == "auto"
            else orientations
        ),
        # `http` is refused, but on the local network (the server of `ios dev`)
        "NSAppTransportSecurity": {"NSAllowsLocalNetworking": True},
        # the file picker of Tauri mentions the photos: the App Store wants a text
        "NSPhotoLibraryUsageDescription": "To choose pictures and videos.",
        # the app only uses the usual encryption (https): App Store Connect asks
        "ITSAppUsesNonExemptEncryption": False,
    }
    if options.fullscreen:
        info |= {"UIStatusBarHidden": True, "PytauriKeepAwake": True}
    if options.orientation != "auto" or options.fullscreen:
        info["UIRequiresFullScreen"] = True
    for plugin in plugins:
        _merge(info, plugin.info)
    if own.is_file():
        _merge(info, plistlib.loads(own.read_bytes()))
    return info


def _merge(info: dict[str, Any], more: dict[str, Any]) -> None:
    for key, value in more.items():
        old = info.get(key)
        if isinstance(old, dict) and isinstance(value, dict):
            _merge(old, value)  # pyright: ignore[reportUnknownArgumentType]
        elif (
            isinstance(old, list)
            and isinstance(value, list)
            and "Orientation" not in key
        ):
            info[key] = [*old, *(v for v in value if v not in old)]  # pyright: ignore[reportUnknownVariableType]
        else:
            info[key] = value


_EMBED = """\
# Python, the packages and the native libraries, that `pytauri-next ios` prepared
set -eu
from="$PYTAURI_ROOT/$PLATFORM_NAME"
if [ ! -d "$from/python" ]; then
  echo "error: run \\`pytauri-next ios build\\` first: it prepares Python for $PLATFORM_NAME" >&2
  exit 1
fi
rsync -a --delete "$from/python/" "$CODESIGNING_FOLDER_PATH/python/"
mkdir -p "$CODESIGNING_FOLDER_PATH/Frameworks"
rsync -a "$from/Frameworks/" "$CODESIGNING_FOLDER_PATH/Frameworks/"
if [ -n "${EXPANDED_CODE_SIGN_IDENTITY:-}" ]; then
  /usr/bin/codesign --force --timestamp=none --sign "$EXPANDED_CODE_SIGN_IDENTITY" \\
    "$CODESIGNING_FOLDER_PATH/Frameworks/"*.framework
fi
"""


def sync_host(
    root: Path,
    app_dir: Path,
    *,
    out: Path | None = None,
    plugins: list[SwiftPlugin] | None = None,
    runtime: Path | None = None,
) -> Path:
    """Make `src-ios/`, the Xcode project of the app, follow `app.toml`.

    The project is copied once, and then belongs to the app. `out`: the directory with one
    `build_root` for each slice; `runtime`: the Swift files of the wheel.
    """
    config = android.app_config(app_dir)
    options = python.settings(root)
    host = root / HOST_DIR
    if not (host / "App.xcodeproj").is_dir():
        shutil.copytree(TEMPLATE, host, dirs_exist_ok=True)
    ignore_build_outputs(root)
    generated = host / GENERATED
    keys = {
        "PRODUCT_BUNDLE_IDENTIFIER": bundle_id(config),
        "PRODUCT_NAME": "App",
        "MARKETING_VERSION": str(config.get("version", "0.1.0")).partition("-")[0],
        "CURRENT_PROJECT_VERSION": str(build_number(config)),
        "IPHONEOS_DEPLOYMENT_TARGET": python.MIN_VERSION,
        "INFOPLIST_FILE": f"{GENERATED}/Info.plist",
        "PYTAURI_ROOT": str(out or root / "target" / "ios"),
        "FRAMEWORK_SEARCH_PATHS": '"$(PYTAURI_ROOT)/$(PLATFORM_NAME)/Frameworks"',
        "LD_RUNPATH_SEARCH_PATHS": "@executable_path/Frameworks",
        "OTHER_LDFLAGS": "-framework PytauriHost -framework Python",
        "SDKROOT": "iphoneos",
        "SUPPORTED_PLATFORMS": "iphoneos iphonesimulator",
        "ARCHS": "arm64",
        "TARGETED_DEVICE_FAMILY": "1,2",
        "ASSETCATALOG_COMPILER_APPICON_NAME": "AppIcon",
        "SWIFT_VERSION": "5.0",
        "CLANG_ENABLE_MODULES": "YES",
        "ENABLE_USER_SCRIPT_SANDBOXING": "NO",
        "SUPPORTS_MACCATALYST": "NO",
    }
    if team := find_team(options):
        keys["DEVELOPMENT_TEAM"] = team
    text = "// Generated by pytauri-next, at each build: change app.toml, or the target in Xcode\n"
    text += "".join(f"{k} = {v}\n" for k, v in keys.items())
    write = android.write
    write(generated / "app.xcconfig", text)
    write(generated / "embed.sh", _EMBED)
    if plugins is None:
        if not (generated / "Info.plist").is_file():
            plugins = []
        else:
            return host
    info = info_plist(config, plugins, options, host / "App" / "Info.plist")
    write(generated / "Info.plist", plistlib.dumps(info))
    files = {
        Path("plugins") / p.name / s.name: s.read_bytes()
        for p in plugins
        for s in p.sources
    }
    table = "".join(f'  "{p.name}": {p.class_name}.self,\n' for p in plugins)
    files[Path("Plugins.swift")] = (
        "// Generated by pytauri-next: the `plugin.toml` of the packages of the app\n"
        f"let pytauriPlugins: [String: Plugin.Type] = [{chr(10) + table if table else ':'}]\n"
    ).encode()
    if runtime is not None:
        files |= {
            Path(p.name): p.read_bytes() for p in (runtime / "swift").glob("*.swift")
        }
    android.mirror(files, generated / "swift")
    return host


def bundle_id(config: dict[str, Any]) -> str:
    """The iOS name of the app: the `identifier` of `app.toml`, without `_`."""
    value = str(config.get("identifier", "")).replace("_", "-")
    if not re.fullmatch(r"[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)+", value):
        raise IosError(
            f"`identifier` in app.toml is not a name for iOS: {value!r} (e.g. com.example.my-app)"
        )
    return value


def build_number(config: dict[str, Any]) -> str:
    """What the App Store orders the builds of a version by.

    `bundle.ios.bundleVersion` in `app.toml` sets another one than the version.
    """
    number = config.get("bundle", {}).get("ios", {}).get("bundleVersion")
    return str(number or str(config.get("version", "0.1.0")).partition("-")[0])


def teams() -> dict[str, str]:
    """The developer teams whose certificates are on this Mac: identifier -> name."""
    if sys.platform != "darwin":
        return {}
    found = subprocess.run(
        ["security", "find-certificate", "-a", "-c", "Apple Development", "-p"],
        capture_output=True,
        text=True,
        check=False,
    ).stdout
    known: dict[str, str] = {}
    for pem in re.findall(r"-----BEGIN.*?-----END CERTIFICATE-----", found, re.DOTALL):
        subject = subprocess.run(
            ["openssl", "x509", "-noout", "-subject", "-nameopt", "multiline,utf8"],
            input=pem,
            capture_output=True,
            text=True,
            check=False,
        ).stdout
        team = re.search(r"organizationalUnitName\s*=\s*(\w{10})\b", subject)
        name = re.search(r"organizationName\s*=\s*(.+)", subject)
        if team:
            known[team[1]] = name[1].strip() if name else ""
    return known


def find_team(options: Settings) -> str | None:
    """The developer team: a setting, the environment, or the only one of this Mac."""
    if team := os.environ.get("PYTAURI_IOS_TEAM") or options.team:
        return team
    known = list(teams())
    return known[0] if len(known) == 1 else None


def need_team(options: Settings) -> str:
    """The team that signs the app; an error that says what to do without one."""
    if team := find_team(options):
        return team
    known = teams()
    if not known:
        raise IosError(
            "an app for an iPhone is signed by a team: add your Apple ID in Xcode > "
            "Settings > Accounts, then create a certificate there (Manage Certificates)"
        )
    names = "\n".join(f'    team = "{team}"  # {name}' for team, name in known.items())
    raise IosError(
        f"several teams can sign the app: choose one in pyproject.toml\n\n"
        f"    [tool.pytauri-next.ios]\n{names}"
    )


_IGNORE_MARK = "# pytauri-next ios: build outputs"
_IGNORED = (f"{HOST_DIR}/{GENERATED}/", f"{HOST_DIR}/**/xcuserdata/")


def ignore_build_outputs(root: Path) -> None:
    """List what each build writes in the project's `.gitignore`. Idempotent."""
    path = root / ".gitignore"
    text = path.read_text("utf-8") if path.is_file() else ""
    if _IGNORE_MARK not in text:
        gap = "\n" if text and not text.endswith("\n\n") else ""
        path.write_text(
            text + gap + "\n".join((_IGNORE_MARK, *_IGNORED)) + "\n", "utf-8"
        )


def set_icon(host: Path, app_dir: Path) -> bool:
    """Make the first PNG of `bundle.icon` (`app.toml`) the icon of the app.

    Only when that image changed since the last time. Returns whether it was updated.
    """
    from PIL import Image  # noqa: PLC0415

    source = android.icon_source(app_dir)
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    stamp = host / "icon.sha256"
    if stamp.is_file() and stamp.read_text("utf-8").strip() == digest:
        return False
    icon = Image.open(source).convert("RGBA")
    icon = icon.resize((1024, 1024), Image.Resampling.LANCZOS)  # pyright: ignore[reportUnknownMemberType]
    # the App Store refuses transparency
    page = Image.new("RGB", icon.size, "white")
    page.paste(icon, mask=icon)
    page.save(host / "App" / "Assets.xcassets" / "AppIcon.appiconset" / "icon.png")
    stamp.write_text(digest + "\n", "utf-8")
    return True


# --- xcodebuild -------------------------------------------------------------------


def _xcodebuild(host: Path, *args: str, log: Path) -> None:
    """Run it, its thousands of lines in `log`; the errors in the exception."""
    cmd = [
        "xcodebuild",
        "-project",
        str(host / "App.xcodeproj"),
        "-scheme",
        "App",
        *args,
    ]
    log.parent.mkdir(parents=True, exist_ok=True)
    with log.open("w", encoding="utf-8") as file:
        result = subprocess.run(cmd, stdout=file, stderr=subprocess.STDOUT, check=False)
    if result.returncode != 0:
        lines = log.read_text("utf-8", "replace").splitlines()
        errors = (
            list(dict.fromkeys(x.strip() for x in lines if "error:" in x))
            or lines[-15:]
        )
        raise IosError(
            "\n".join([*errors[:20], f"xcodebuild failed. All of its output: {log}"])
        )


def write_config(root: Path, app: str, *, release: bool) -> None:
    """`pytauri.json`, read by the native side (`crates/ios-host`)."""
    config = {"main": app if ":" in app else f"{app}:main", "debug": not release}
    (root / "python" / "pytauri.json").write_text(json.dumps(config), "utf-8")


def build_app(host: Path, target: Slice, work: Path, *, release: bool) -> Path:
    """Build `App.app` for a simulator, or for the iPhones of the developer."""
    name = "Release" if release else "Debug"
    kind = "iOS Simulator" if target.simulator else "iOS"
    signing = [] if target.simulator else ["-allowProvisioningUpdates"]
    _xcodebuild(
        host,
        *("-configuration", name, "-destination", f"generic/platform={kind}"),
        *("-derivedDataPath", str(work / "xcode"), *signing, "build"),
        log=work / "xcodebuild.log",
    )
    app = work / "xcode" / "Build" / "Products" / f"{name}-{target.name}" / "App.app"
    if not app.is_dir():
        raise IosError(f"xcodebuild made no {app}")
    return app


def build_ipa(host: Path, work: Path, method: str) -> Path:
    """Build the signed `.ipa`: for the App Store, or for the iPhones of the team."""
    archive = work / "App.xcarchive"
    shutil.rmtree(archive, ignore_errors=True)
    _xcodebuild(
        host,
        *("-configuration", "Release", "-destination", "generic/platform=iOS"),
        *("-derivedDataPath", str(work / "xcode"), "-archivePath", str(archive)),
        *("-allowProvisioningUpdates", "archive"),
        log=work / "xcodebuild.log",
    )
    out = work / "ipa"
    shutil.rmtree(out, ignore_errors=True)
    with tempfile.NamedTemporaryFile(suffix=".plist") as options:
        options.write(plistlib.dumps({"method": method}))
        options.flush()
        result = subprocess.run(
            [
                *("xcodebuild", "-exportArchive", "-archivePath", str(archive)),
                *("-exportPath", str(out), "-exportOptionsPlist", options.name),
                "-allowProvisioningUpdates",
            ],
            capture_output=True,
            text=True,
            check=False,
        )
    found = next(out.glob("*.ipa"), None)
    if found is None:
        errors = [
            x for x in (result.stdout + result.stderr).splitlines() if "error:" in x
        ]
        raise IosError("\n".join([*errors, "the .ipa could not be made"]))
    return found


# --- devices ----------------------------------------------------------------------


def _simctl(*args: str, check: bool = True) -> str:
    result = subprocess.run(
        ["xcrun", "simctl", *args], capture_output=True, text=True, check=False
    )
    if check and result.returncode != 0:
        raise IosError(f"`simctl {' '.join(args)}` failed: {result.stderr.strip()}")
    return result.stdout


class Simulator:
    """A simulator of this Mac. Its files are those of the Mac: nothing to copy to it."""

    slice = SLICES["simulator"]

    def __init__(
        self, udid: str, label: str, version: tuple[int, ...], booted: bool
    ) -> None:
        self.udid = udid
        self.label = label
        self.version = version
        self.booted = booted

    def open(self) -> None:
        """Start it, and show its window."""
        if not self.booted:
            _simctl("boot", self.udid, check=False)
            _simctl("bootstatus", self.udid, "-b")
            self.booted = True
        subprocess.run(["open", "-a", "Simulator"], check=False, capture_output=True)

    def install(self, app: Path) -> None:
        """Install or update the app, keeping its data."""
        _simctl("install", self.udid, str(app))

    def data(self, bundle: str) -> Path:
        """The private directory of the app."""
        out = _simctl(
            "get_app_container", self.udid, bundle, "data", check=False
        ).strip()
        if not out:
            raise IosError(f"{bundle} is not installed on {self.label}")
        return Path(out)

    def installed(self, bundle: str) -> str:
        """Which build is installed; empty without."""
        out = _simctl(
            "get_app_container", self.udid, bundle, "app", check=False
        ).strip()
        return f"{out}:{Path(out).stat().st_mtime}" if out else ""

    def launch(self, bundle: str) -> list[str]:
        """The command that starts the app again, and shows its output until it ends."""
        options = ("--console-pty", "--terminate-running-process")
        return ["xcrun", "simctl", "launch", *options, self.udid, bundle]

    def start(self, bundle: str) -> None:
        """Start the app again, without its output."""
        _simctl("launch", "--terminate-running-process", self.udid, bundle)

    def stop(self, bundle: str) -> None:
        """Stop the app."""
        _simctl("terminate", self.udid, bundle, check=False)

    def connected(self) -> bool:
        """Whether it is still open."""
        return any(s.udid == self.udid and s.booted for s in simulators())

    def push(
        self, bundle: str, name: str, files: dict[str, bytes], *, clean: bool
    ) -> None:
        """Write files in `Library/pytauri/<name>` of the app; `clean`: only them."""
        directory = self.data(bundle) / "Library" / "pytauri" / name
        if clean:
            shutil.rmtree(directory, ignore_errors=True)
        for path, content in files.items():
            (directory / path).parent.mkdir(parents=True, exist_ok=True)
            (directory / path).write_bytes(content)

    def remove(self, bundle: str, names: list[str]) -> None:
        """Remove files or directories of `Library/pytauri`."""
        for name in names:
            path = self.data(bundle) / "Library" / "pytauri" / name
            shutil.rmtree(path, ignore_errors=True) if path.is_dir() else path.unlink(
                missing_ok=True
            )

    def append(self, bundle: str, name: str, line: str) -> None:
        """Add a line to a file of `Library/pytauri`."""
        with (self.data(bundle) / "Library" / "pytauri" / name).open(
            "a", encoding="utf-8"
        ) as f:
            f.write(line)


def simulators() -> list[Simulator]:
    """Those of iOS, the best one to start first."""
    try:
        data = json.loads(_simctl("list", "devices", "available", "--json"))["devices"]
    except (IosError, OSError, ValueError):
        return []
    found: list[Simulator] = []
    for runtime, devices in data.items():
        match = re.search(r"\.iOS-([\d-]+)$", runtime)
        if match is None:
            continue
        version = tuple(int(x) for x in match[1].split("-"))
        found += [
            Simulator(d["udid"], d["name"], version, d["state"] == "Booted")
            for d in devices
        ]
    # an iPhone rather than an iPad, of the last iOS
    found.sort(
        key=lambda s: (s.booted, s.label.startswith("iPhone"), s.version), reverse=True
    )
    return found


class Iphone:
    """An iPhone or an iPad, by cable or Wi-Fi, through `devicectl`."""

    slice = SLICES["device"]

    def __init__(self, udid: str, label: str) -> None:
        self.udid = udid
        self.label = label

    def _run(self, *args: str, check: bool = True) -> dict[str, Any]:
        with tempfile.NamedTemporaryFile(suffix=".json") as out:
            result = subprocess.run(
                [
                    *("xcrun", "devicectl", *args[:3], "--device", self.udid),
                    *("--json-output", out.name, *args[3:]),
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            if check and result.returncode != 0:
                error = (result.stderr or result.stdout).strip()
                raise IosError(f"`devicectl {' '.join(args[:3])}` failed: {error}")
            text = Path(out.name).read_text("utf-8")
        return json.loads(text).get("result", {}) if text else {}

    def open(self) -> None:
        """Nothing to start."""

    def install(self, app: Path) -> None:
        """Install or update the app, keeping its data."""
        self._run("device", "install", "app", str(app))

    def installed(self, bundle: str) -> str:
        """Which build is installed; empty without."""
        found = self._run("device", "info", "apps", "--bundle-id", bundle, check=False)
        return json.dumps(found.get("apps", [])[:1]) if found.get("apps") else ""

    def launch(self, bundle: str) -> list[str]:
        """The command that starts the app again, and shows its output until it ends."""
        options = ("--console", "--terminate-existing", "--device", self.udid)
        return ["xcrun", "devicectl", "device", "process", "launch", *options, bundle]

    def start(self, bundle: str) -> None:
        """Start the app again, without its output."""
        self._run("device", "process", "launch", "--terminate-existing", bundle)

    def stop(self, _bundle: str) -> None:
        """Stop the app."""
        apps = self._run("device", "info", "processes", check=False).get(
            "runningProcesses", []
        )
        for process in apps:
            if "/App.app/" in str(process.get("executable", "")):
                pid = str(process["processIdentifier"])
                self._run(
                    "device",
                    "process",
                    "signal",
                    "--pid",
                    pid,
                    "--signal",
                    "SIGKILL",
                    check=False,
                )

    def connected(self) -> bool:
        """Whether the Mac reaches it."""
        return any(d.udid == self.udid for d in iphones())

    def push(
        self, bundle: str, name: str, files: dict[str, bytes], *, clean: bool
    ) -> None:
        """Write files in `Library/pytauri/<name>` of the app; `clean`: only them."""
        with tempfile.TemporaryDirectory() as tmp:
            for path, content in files.items():
                (Path(tmp) / path).parent.mkdir(parents=True, exist_ok=True)
                (Path(tmp) / path).write_bytes(content)
            self._run(
                *("device", "copy", "to", "--domain-type", "appDataContainer"),
                *("--domain-identifier", bundle, "--source", f"{tmp}/."),
                *("--destination", f"Library/pytauri/{name}"),
                *(["--remove-existing-content", "true"] if clean else []),
            )

    def remove(self, bundle: str, names: list[str]) -> None:
        """`devicectl` cannot: the next `push(clean=True)` does it."""

    def append(self, bundle: str, name: str, line: str) -> None:
        """Add a line to a file of `Library/pytauri`: it is copied again."""
        self._lines = getattr(self, "_lines", "") + line
        directory, _, file = name.rpartition("/")
        self.push(bundle, directory, {file: self._lines.encode()}, clean=False)


def iphones() -> list[Iphone]:
    """The iPhones and iPads that this Mac reaches."""
    with tempfile.NamedTemporaryFile(suffix=".json") as out:
        subprocess.run(
            ["xcrun", "devicectl", "list", "devices", "--json-output", out.name],
            capture_output=True,
            check=False,
        )
        try:
            devices = json.loads(Path(out.name).read_text("utf-8"))["result"]["devices"]
        except (ValueError, KeyError):
            return []
    return [
        Iphone(d["hardwareProperties"]["udid"], d["deviceProperties"]["name"])
        for d in devices
        if d.get("hardwareProperties", {}).get("platform") == "iOS"
        and d.get("connectionProperties", {}).get("tunnelState") != "unavailable"
    ]


def find_device(wanted: str | None) -> Simulator | Iphone:
    """The device named `wanted` (or its UDID); else an open simulator, else one to open."""
    known = simulators()
    if wanted is None:
        if not known:
            raise IosError(
                "no simulator: install one in Xcode > Settings > Components > iOS"
            )
        return known[0]
    found = [d for d in (*known, *iphones()) if wanted in (d.udid, d.label)]
    if not found:
        names = ", ".join(sorted({d.label for d in (*known, *iphones())}))
        raise IosError(f"no device named {wanted!r}. There are: {names}")
    return found[0]


# --- `ios dev` --------------------------------------------------------------------


def build_fingerprint(
    root: Path, app_dir: Path, wheels: list[Path], pytauri_src: Path | None
) -> str:
    """What the app on the device is built from, but its code, its page and its packages."""
    host = root / HOST_DIR
    paths = sorted(
        p
        for p in host.rglob("*")
        if GENERATED not in p.parts and "xcuserdata" not in p.parts
    )
    paths += sorted(p for p in app_dir.rglob("*") if is_native(p))
    for directory in wheels:
        paths += sorted(directory.glob("*.whl"))
    if pytauri_src is not None:
        paths += sorted(
            (pytauri_src / phone.SRC_WHEELS.replace("android", "ios")).glob("*.whl")
        )
        paths += sorted((pytauri_src / "python/pytauri/src").rglob("*.py"))
    config = android.app_config(app_dir)
    used = {
        k: config.get(k) for k in ("identifier", "productName", "version", "plugins")
    }
    used |= {
        "icon": config.get("bundle", {}).get("icon"),
        "settings": str(python.settings(root)),
    }
    return android.digest(used, paths)


def is_native(path: Path) -> bool:
    """Whether a file is compiled into the app: Swift, and what describes it."""
    return path.suffix == ".swift" or path.name == "plugin.toml"


def share_port(url: str) -> str:
    """Give the server `url` of this Mac, that only listens to it, to the local network.

    As long as this process runs. Returns the address for an iPhone.
    """
    parts = urlsplit(url)
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
        probe.connect(("192.0.2.1", 9))  # nothing is sent: which network is used
        address = probe.getsockname()[0]
    server = socket.create_server(("", 0))

    def copy(source: socket.socket, target: socket.socket) -> None:
        with suppress(OSError):
            while data := source.recv(65536):
                target.sendall(data)
        with suppress(OSError):
            target.shutdown(socket.SHUT_WR)

    def accept() -> None:
        while True:
            client, _ = server.accept()
            try:
                upstream = socket.create_connection((parts.hostname, parts.port or 80))
            except OSError:
                client.close()
                continue
            for pair in ((client, upstream), (upstream, client)):
                threading.Thread(target=copy, args=pair, daemon=True).start()

    threading.Thread(target=accept, daemon=True).start()
    return f"{parts.scheme}://{address}:{server.getsockname()[1]}{parts.path}"
