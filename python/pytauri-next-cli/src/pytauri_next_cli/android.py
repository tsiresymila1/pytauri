"""Android: generate the Gradle project, stage the Python root, build a signed APK/AAB.

The Python root is a cross-compiled CPython prepared beforehand (`--python-root`: a dir with
`lib/python3.14/` and `lib/libpython3.14.so`). It is packed as `assets/python.zip` (one stored
zip: aapt drops `_*` directories from loose assets) and `libpython` goes to `jniLibs`.

Signing reads the env vars `PYTAURI_ANDROID_KEYSTORE`, `PYTAURI_ANDROID_KEYSTORE_PASSWORD`,
`PYTAURI_ANDROID_KEY_ALIAS` and `PYTAURI_ANDROID_KEY_PASSWORD`, written to `gen/android/keystore.properties`.
Without them the release build stays unsigned.
"""

from __future__ import annotations

import hashlib
import io
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tarfile
import time
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from xml.etree import ElementTree as ET

from pytauri_next_cli._android_python import (
    ABIS,
    CACHE,
    ORIENTATIONS,
    SRC_WHEELS,
    AndroidError,
    Settings,
    settings,
    stage,
)

if sys.version_info >= (3, 11):
    import tomllib
else:
    import tomli as tomllib  # pyright: ignore[reportMissingImports]

ABI = ABIS["aarch64"].name
_MARK = "// pytauri-next: release signing"
_SIGNING = f"""
    {_MARK}
    signingConfigs {{
        create("release") {{
            val props = Properties()
            rootProject.file("keystore.properties").takeIf {{ it.exists() }}?.inputStream()?.use {{ props.load(it) }}
            props.getProperty("storeFile")?.let {{ storeFile = file(it) }}
            storePassword = props.getProperty("password")
            keyAlias = props.getProperty("keyAlias")
            keyPassword = props.getProperty("keyPassword")
        }}
    }}
"""
_ENV = {
    "storeFile": "PYTAURI_ANDROID_KEYSTORE",
    "password": "PYTAURI_ANDROID_KEYSTORE_PASSWORD",
    "keyAlias": "PYTAURI_ANDROID_KEY_ALIAS",
    "keyPassword": "PYTAURI_ANDROID_KEY_PASSWORD",
}


def patch_gradle(gradle_file: Path) -> bool:
    """Add a `release` signing config to the generated `app/build.gradle.kts`. Idempotent.

    Returns True if the file changed.
    """
    text = gradle_file.read_text("utf-8")
    if _MARK in text:
        return False
    if "    buildTypes {" not in text:
        raise AndroidError(
            f"no `buildTypes` block in {gradle_file}; regenerate with `android init`"
        )
    text = text.replace("    buildTypes {", _SIGNING + "    buildTypes {", 1)
    text = text.replace(
        '        getByName("release") {\n',
        '        getByName("release") {\n            signingConfig = signingConfigs.getByName("release")\n',
        1,
    )
    gradle_file.write_text(text, "utf-8")
    return True


def _property(value: str) -> str:
    r"""Escape a value of a Java `.properties` file (`C:\key` would lose its backslash)."""
    escaped = value.replace("\\", "\\\\")
    if escaped.startswith(" "):
        escaped = "\\" + escaped
    utf16 = escaped.encode("utf-16-be")
    units = (int.from_bytes(utf16[i : i + 2], "big") for i in range(0, len(utf16), 2))
    return "".join(chr(u) if u < 128 else f"\\u{u:04x}" for u in units)


def write_keystore_properties(gen_dir: Path, env: dict[str, str] | None = None) -> bool:
    """Write `keystore.properties` from the env vars. Returns False (and writes nothing) if unset."""
    env = os.environ if env is None else env
    values = {key: env.get(var) for key, var in _ENV.items()}
    if not all(values.values()):
        return False
    lines = [f"{key}={_property(value)}" for key, value in values.items() if value]
    (gen_dir / "keystore.properties").write_text("\n".join(lines) + "\n", "utf-8")
    return True


def stage_python_root(python_root: Path, gen_dir: Path) -> tuple[Path, Path]:
    """Pack the Python root into `assets/python.zip` and copy the native libraries into `jniLibs`.

    The libraries directly in `lib/` (`libpython3.14.so`, and the `lib*_python.so` of the
    official CPython for Android: OpenSSL, SQLite) are loaded by the Android linker from
    the APK's native library dir, so they go to `jniLibs`, not into the zip.
    Returns `(zip_path, libpython_path)`.
    """
    lib = python_root / "lib"
    stdlib = lib / "python3.14"
    libpython = lib / "libpython3.14.so"
    if not stdlib.is_dir() or not libpython.is_file():
        raise AndroidError(
            f"not a Python root (need lib/python3.14 and lib/libpython3.14.so): {python_root}"
        )

    assets = gen_dir / "app" / "src" / "main" / "assets"
    assets.mkdir(parents=True, exist_ok=True)
    zip_path = assets / "python.zip"
    zip_path.unlink(missing_ok=True)
    # deflated: aapt stores `.zip` assets as they are, the APK would carry it uncompressed
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as z:
        for path in sorted(python_root.rglob("*")):
            rel = path.relative_to(python_root)
            if (
                not path.is_file()
                or "__pycache__" in rel.parts
                or (path.parent == lib and ".so" in path.name)
            ):
                continue
            z.write(path, rel.as_posix())

    jni = gen_dir / "app" / "src" / "main" / "jniLibs" / ABI
    jni.mkdir(parents=True, exist_ok=True)
    for so in [libpython, *sorted(lib.glob("lib*_python.so"))]:
        shutil.copy2(so, jni / so.name)
    return zip_path, jni / libpython.name


def run_tauri(
    tauri_dir: Path, args: list[str], *, env: dict[str, str] | None = None
) -> None:
    """Run `cargo tauri android <args>` in the project's `src-tauri`."""
    run_cargo_tauri(tauri_dir, ["android", *args], env=env)


def run_cargo_tauri(
    tauri_dir: Path, args: list[str], *, env: dict[str, str] | None = None
) -> None:
    """Run `cargo tauri <args>` in `tauri_dir`."""
    if shutil.which("cargo") is None:
        raise AndroidError("cargo not found")
    cmd = ["cargo", "tauri", *args]
    result = subprocess.run(
        cmd, cwd=tauri_dir, env={**os.environ, **(env or {})}, check=False
    )
    if result.returncode != 0:
        raise AndroidError(
            f"`{' '.join(cmd)}` failed with exit code {result.returncode}"
        )


def init(tauri_dir: Path) -> None:
    """Generate the Gradle project if missing, then add the release signing config."""
    gen = tauri_dir / "gen" / "android"
    if not gen.is_dir():
        run_tauri(tauri_dir, ["init", "--skip-targets-install"])
    patch_gradle(gen / "app" / "build.gradle.kts")


def build(
    tauri_dir: Path,
    python_root: Path,
    *,
    aab: bool = True,
    env: dict[str, str] | None = None,
) -> Path:
    """Stage the Python root, sign with the env keystore, and build the release AAB (or APK).

    Returns the path of the built `.aab` or `.apk`.
    """
    gen = tauri_dir / "gen" / "android"
    if not gen.is_dir():
        raise AndroidError("no gen/android: run `pytauri-next android init` first")
    patch_gradle(gen / "app" / "build.gradle.kts")
    stage_python_root(python_root, gen)
    write_keystore_properties(gen, env)
    run_tauri(
        tauri_dir,
        ["build", "--aab" if aab else "--apk", "--target", "aarch64"],
        env=env,
    )
    suffix = "aab" if aab else "apk"
    found = sorted(gen.rglob(f"*-release.{suffix}"), key=lambda p: p.stat().st_mtime)
    if not found:
        raise AndroidError(f"no release .{suffix} produced under {gen}")
    return found[-1]


# --- apps without Rust (`pytauri_wheel`): the Gradle project --------------------

HOST_DIR = "src-android"
"""The Android project of an app, next to its `pyproject.toml`."""
GENERATED = ".pytauri"
"""In the project: what each build writes again."""
TEMPLATE = Path(__file__).parent / "templates" / "android-project"
MAVEN = "maven"
"""In the Android wheel and `GENERATED`: the Android libraries, a Maven repository."""
ACTIVITY = "pytauri.host.MainActivity"
"""The same Java package in every app: the native library is built for it. What Android
and Google Play know an app by is its `applicationId`."""


def find_pytauri_src() -> Path | None:
    """`PYTAURI_NEXT_SRC`: a checkout of pytauri-next to use, instead of the releases.

    Its Android wheels are made by `scripts/android/build_host.py`.
    """
    env = os.environ.get("PYTAURI_NEXT_SRC")
    return Path(env).resolve() if env else None


def _default_sdk() -> Path:
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Android" / "sdk"
    if sys.platform == "win32":
        return Path(os.environ.get("LOCALAPPDATA", "")) / "Android" / "Sdk"
    return Path.home() / "Android" / "Sdk"


def _java_version(home: Path) -> int:
    """The major version of a JDK; 0 if it is not one."""
    java = home / "bin" / ("java.exe" if sys.platform == "win32" else "java")
    try:
        out = subprocess.run(
            [str(java), "-version"], capture_output=True, text=True, check=False
        )
    except OSError:
        return 0
    match = re.search(r'version "(?:1\.)?(\d+)', out.stderr + out.stdout)
    return int(match.group(1)) if match and out.returncode == 0 else 0


def java_home() -> Path | None:
    """A JDK 17 or later: `JAVA_HOME`, the one on `PATH`, or Android Studio's own."""
    found = [Path(home)] if (home := os.environ.get("JAVA_HOME")) else []
    if java := shutil.which("java"):
        found.append(Path(java).resolve().parent.parent)
    if sys.platform == "darwin":
        apps = [Path("/Applications"), Path.home() / "Applications"]
        found += [a / "Android Studio.app/Contents/jbr/Contents/Home" for a in apps]
    elif sys.platform == "win32":
        programs = os.environ.get("PROGRAMFILES", "C:/Program Files")
        found.append(Path(programs) / "Android" / "Android Studio" / "jbr")
    else:
        places = (
            "/opt",
            "/usr/local",
            str(Path.home()),
            "/snap/android-studio/current",
        )
        found += [Path(p) / "android-studio" / "jbr" for p in places]
    return next((h for h in found if _java_version(h) >= 17), None)


def _need_java() -> Path:
    home = java_home()
    if home is None:
        raise AndroidError(
            "no Java 17 or later: install Android Studio, which has one, or set JAVA_HOME"
        )
    return home


def report() -> list[str]:
    """For `pytauri-next info`: what building for Android needs."""
    ok = "✔"
    try:
        env = sdk_env()
        sdk = [f"    {ok} SDK: {env['ANDROID_HOME']}"]
    except AndroidError as e:
        return ["[✗] Android (only to make Android apps)", f"    ✗ {e}"]
    java = java_home()
    sdk.append(
        f"    {ok} Java {_java_version(java)}: {java}"
        if java
        else "    ✗ no Java 17 or later: install Android Studio, or set JAVA_HOME"
    )
    try:
        out = subprocess.run(
            [adb(env), "devices", "-l"], capture_output=True, text=True, check=False
        ).stdout
    except OSError:
        sdk.append("    ✗ no adb: install the Platform-Tools in Android Studio")
        return ["[✗] Android", *sdk]
    for line in out.splitlines()[1:]:
        serial, _, rest = line.partition(" ")
        state = rest.split()[0] if rest.split() else ""
        if state == "device":
            model = re.search(r"model:(\S+)", rest)
            sdk.append(f"    {ok} device: {model[1] if model else '?'} ({serial})")
        elif state == "unauthorized":
            sdk.append(
                f"    ✗ {serial}: accept this computer on the screen of the phone"
            )
    if not any("device: " in line for line in sdk):
        sdk.append("    - no phone nor emulator is connected")
    return [f"[{ok if java else '✗'}] Android", *sdk]


def saved_key(name: str) -> tuple[Path, dict[str, str]] | None:
    """The key made by `android keystore` for the app `name`: its file, its environment."""
    path = Path.home() / ".pytauri-next" / f"{name}.env"
    if not path.is_file():
        return None
    pairs = (line.partition("=") for line in path.read_text("utf-8").splitlines())
    values = {k: "".join(shlex.split(v)) for k, _, v in pairs if k in _ENV.values()}
    return (path, values) if len(values) == len(_ENV) else None


def sdk_env() -> dict[str, str]:
    """The environment with `ANDROID_HOME`, `NDK_HOME` (if any) and the build cache."""
    env = dict(os.environ)
    sdk = env.get("ANDROID_HOME") or env.get("ANDROID_SDK_ROOT")
    if not sdk:
        default = _default_sdk()
        if not default.is_dir():
            raise AndroidError(
                f"no Android SDK in {default}: install Android Studio, or set ANDROID_HOME"
            )
        sdk = str(default)
    env["ANDROID_HOME"] = sdk
    # only needed to build packages, and to make their libraries smaller
    ndk = env.get("NDK_HOME") or env.get("ANDROID_NDK_HOME")
    if not ndk:
        versions = sorted(
            (p for p in (Path(sdk) / "ndk").glob("*") if p.is_dir()),
            key=lambda p: [int(x) if x.isdigit() else 0 for x in p.name.split(".")],
        )
        ndk = str(versions[-1]) if versions else None
    if ndk:
        env["NDK_HOME"] = env["ANDROID_NDK_HOME"] = ndk
    # Gradle may look elsewhere on Linux: one debug key, or an app signed with the other
    # one could not be updated
    env.setdefault("ANDROID_USER_HOME", str(Path.home() / ".android"))
    # the packages in Rust, built from source
    env.setdefault("CARGO_TARGET_DIR", str(CACHE / "target"))
    return env


def app_config(app_dir: Path) -> dict[str, Any]:
    """`app.toml` of the app."""
    return tomllib.loads((app_dir / "app.toml").read_text("utf-8"))


def write(path: Path, content: str | bytes) -> None:
    """Write `path` if it changes: Gradle rebuilds what has a new date."""
    data = content.encode("utf-8") if isinstance(content, str) else content
    if not path.is_file() or path.read_bytes() != data:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)


def mirror(files: dict[Path, bytes], directory: Path) -> None:
    """Make `directory` hold `files` only, next to the outputs of Gradle (`build/`)."""
    for path in directory.rglob("*"):
        rel = path.relative_to(directory)
        if path.is_file() and rel not in files and "build" not in rel.parts:
            path.unlink()
    for rel, data in files.items():
        write(directory / rel, data)


def application_id(config: dict[str, Any]) -> str:
    """The Android name of the app: the `identifier` of `app.toml`, without `-`."""
    value = str(config.get("identifier", "")).replace("-", "_")
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*(\.[A-Za-z][A-Za-z0-9_]*)+", value):
        raise AndroidError(
            f"`identifier` in app.toml is not a name for Android: {value!r} "
            "(e.g. com.example.my-app)"
        )
    return value


def version_code(config: dict[str, Any]) -> int:
    """What Google Play orders the versions by: 1.2.3 is 1002003, like Tauri.

    `bundle.android.versionCode` in `app.toml` sets another one.
    """
    code = config.get("bundle", {}).get("android", {}).get("versionCode")
    if code is not None:
        return int(code)
    match = re.match(r"(\d+)\.(\d+)\.(\d+)", str(config.get("version", "0.1.0")))
    if match is None:
        raise AndroidError("`version` in app.toml must be like 1.2.3")
    major, minor, patch = map(int, match.groups())
    return max(1, major * 1_000_000 + minor * 1000 + patch)


def _upgrade(host: Path) -> None:
    """Bring a project made by the version 0.9.10 of this CLI up to date."""
    gradle = host / "app" / "build.gradle.kts"
    text = gradle.read_text("utf-8")
    if "pytauri.compress" not in text:
        new = (TEMPLATE / "app" / "build.gradle.kts").read_text("utf-8")
        block = new[new.index("// the permissions and services of the plugins") :]
        write(gradle, text.replace(_APPLY, "").rstrip() + "\n" + block)
    manifest = host / "app" / "src" / "main" / "AndroidManifest.xml"
    old = r"\n    <!-- pytauri-next: Kotlin plugins -->.*?<!-- /pytauri-next -->\n"
    text = manifest.read_text("utf-8")
    write(manifest, re.sub(old, "", text, flags=re.DOTALL))


_APPLY = 'apply(from = rootProject.file(".pytauri/app.gradle.kts"))'


def sync_host(
    root: Path,
    app_dir: Path,
    *,
    runtime: Path | None = None,
    native: list[NativePlugin] | None = None,
) -> Path:
    """Make `src-android/`, the Gradle project of the app, follow `app.toml`.

    The project is copied once, and then belongs to the app. `.pytauri/` is written again
    when something changes: the name and version, the Android libraries
    (`runtime`, from the Android wheel of `pytauri-next-wheel`) and the Kotlin plugins.
    `None` leaves these two as they are.
    """
    config = app_config(app_dir)
    host = root / HOST_DIR
    if (host / "gen" / "android").is_dir():
        raise AndroidError(
            f"{host} was made by another version, with Rust: remove it (it is generated)"
        )
    if not (host / "settings.gradle").is_file():
        shutil.copytree(TEMPLATE, host, dirs_exist_ok=True)
    _upgrade(host)
    ignore_build_outputs(root)
    generated = host / GENERATED
    name = str(config.get("productName", root.name))
    properties = {
        "applicationId": application_id(config),
        "name": name,
        "versionName": str(config.get("version", "0.1.0")),
        "versionCode": str(version_code(config)),
    }
    write(
        generated / "app.properties",
        "".join(f"{k}={_property(v)}\n" for k, v in properties.items()),
    )
    options = settings(root)
    write_activity(host, config, options)
    if runtime is not None:
        libraries = runtime / MAVEN
        mirror(
            {
                p.relative_to(libraries): p.read_bytes()
                for p in libraries.rglob("*")
                if p.is_file()
            },
            generated / MAVEN,
        )
        write(generated / "proguard.pro", (runtime / "proguard.pro").read_bytes())
        # the version 0.9.11 of this CLI had Gradle compile them from their sources
        for old in ("java", "modules"):
            shutil.rmtree(generated / old, ignore_errors=True)
    if native is not None:
        write_native(host, config, native, orientation=options.orientation)
    return host


_ACTIVITY_MARK = "// Generated by pytauri-next. To write your own: remove this line"


def bars_color(config: dict[str, Any]) -> str | None:
    """The `backgroundColor` of the first window, `#rrggbb`."""
    windows = config.get("app", {}).get("windows", [])
    color = str(windows[0].get("backgroundColor", "")) if windows else ""
    return color if re.fullmatch(r"#[0-9a-fA-F]{6}", color) else None


def write_activity(host: Path, config: dict[str, Any], options: Settings) -> None:
    """The Android activity: the page between the system bars, and above the keyboard.

    Android draws apps under its bars, and keeps for itself the taps made there.
    The bars take the `backgroundColor` of the first window of `app.toml`.
    """
    path = host / "app" / "src" / "main" / "java" / "MainActivity.kt"
    if path.is_file() and _ACTIVITY_MARK not in path.read_text("utf-8"):
        return
    color = bars_color(config)
    values = {
        "color": f'"{color}"' if color else "null",
        "edge_to_edge": "true" if options.edge_to_edge else "false",
    }
    template = "FullscreenActivity.kt" if options.fullscreen else "MainActivity.kt"
    text = (Path(__file__).parent / "templates" / template).read_text("utf-8")
    for key, value in values.items():
        text = text.replace("{{" + key + "}}", value)
    write(path, f"{_ACTIVITY_MARK}\n{text}")


# --- Kotlin plugins -------------------------------------------------------------


@dataclass(frozen=True)
class NativePlugin:
    """A Kotlin plugin: `android/plugin.toml` in a Python package, next to its `.kt`."""

    name: str
    """For `pytauri_wheel.android.AndroidPlugin(name)`."""
    class_path: str
    """The Kotlin class, with its package."""
    sources: list[Path]
    permissions: list[str]
    features: list[str]
    dependencies: list[str]
    manifest: str | None = None
    """An `AndroidManifest.xml` to merge in the app's: services, receivers..."""


_IDENTIFIER = r"[A-Za-z_][A-Za-z0-9_]*"
_NATIVE_KEYS = {
    "name": r"[a-z][a-z0-9-]*",
    "class": rf"{_IDENTIFIER}(\.{_IDENTIFIER})+",
}
_OPTIONAL_KEYS = {"enabled-by": r"[a-z][a-z0-9-]*"}
_NATIVE_LISTS = {
    "permissions": r"[A-Za-z0-9_.]+",
    "features": r"[A-Za-z0-9_.]+",
    "dependencies": r"[A-Za-z0-9_.:@+-]+",
}


def find_native(site: Path, config: dict[str, Any]) -> list[NativePlugin]:  # noqa: C901, PLR0912
    """The Kotlin plugins of the packages in `site`.

    Those with `enabled-by = "x"` only if `app.toml` (`config`) has `[plugins.x]`: an app
    does not get permissions that it does not use.
    """
    tables: dict[str, Any] = config.get("plugins", {})
    found: dict[str, NativePlugin] = {}
    for path in sorted(site.glob("**/android/plugin.toml")):
        data = tomllib.loads(path.read_text("utf-8"))
        unknown = sorted(set(data) - {*_NATIVE_KEYS, *_OPTIONAL_KEYS, *_NATIVE_LISTS})
        if unknown:
            raise AndroidError(f"{path}: unknown settings {unknown}")
        # they are written in Rust, Gradle and XML files
        for key, pattern in _NATIVE_KEYS.items():
            if not re.fullmatch(pattern, str(data.get(key, ""))):
                raise AndroidError(f"{path}: `{key}` is missing or invalid")
        for key, pattern in _OPTIONAL_KEYS.items():
            if key in data and not re.fullmatch(pattern, str(data[key])):
                raise AndroidError(f"{path}: `{key}` is invalid")
        table = data.get("enabled-by")
        if table is not None and table not in tables:
            continue
        for key, pattern in _NATIVE_LISTS.items():
            for value in data.get(key, []):
                if not re.fullmatch(pattern, str(value)):
                    raise AndroidError(f"{path}: invalid value in `{key}`: {value!r}")
        sources = sorted(path.parent.rglob("*.kt"))
        if not sources:
            raise AndroidError(f"{path}: no Kotlin file next to it")
        for source in sources:
            if "app.tauri." in source.read_text("utf-8"):
                raise AndroidError(
                    f"{source}: plugins now extend `pytauri.Plugin`, not Tauri's classes. "
                    "See https://pytauri-next.vercel.app/guide/android"
                )
        manifest = path.with_name("AndroidManifest.xml")
        name = str(data["name"])
        if name in found:
            raise AndroidError(f"two Android plugins are named `{name}`: {path}")
        found[name] = NativePlugin(
            name=name,
            class_path=str(data["class"]),
            sources=sources,
            permissions=list(data.get("permissions", [])),
            features=list(data.get("features", [])),
            dependencies=list(data.get("dependencies", [])),
            manifest=(
                _fill_manifest(manifest, tables.get(str(table)) or {})
                if manifest.is_file()
                else None
            ),
        )
    return list(found.values())


_SERVICE_TYPES = {
    "camera": "CAMERA",
    "connectedDevice": "CONNECTED_DEVICE",
    "dataSync": "DATA_SYNC",
    "health": "HEALTH",
    "location": "LOCATION",
    "mediaPlayback": "MEDIA_PLAYBACK",
    "mediaProcessing": "MEDIA_PROCESSING",
    "microphone": "MICROPHONE",
    "phoneCall": "PHONE_CALL",
    "remoteMessaging": "REMOTE_MESSAGING",
    "specialUse": "SPECIAL_USE",
}


def _fill_manifest(path: Path, table: dict[str, Any]) -> str:
    """The manifest of a plugin, with `service_type` of its table in `app.toml`."""
    kind = table.get("service_type", "dataSync")
    if kind not in _SERVICE_TYPES:
        raise AndroidError(
            f"app.toml: `service_type` is one of {sorted(_SERVICE_TYPES)}, not {kind!r}"
        )
    text = path.read_text("utf-8").replace("{{service_type}}", kind)
    return text.replace("{{SERVICE_TYPE}}", _SERVICE_TYPES[kind])


def write_native(
    host: Path,
    config: dict[str, Any],
    plugins: list[NativePlugin],
    *,
    orientation: str = "auto",
) -> None:
    """Add the Android libraries of the app: Tauri's, and its own Kotlin `plugins`."""
    generated = host / GENERATED
    mirror(
        {Path(p.name) / s.name: s.read_bytes() for p in plugins for s in p.sources},
        generated / "plugins",
    )
    # those of the plugins in `app.toml`; the others would add their permissions
    enabled = {f"tauri-plugin-{name}" for name in config.get("plugins", {})}
    libraries = sorted(
        (p.parent.parent.name, p.parent.name)
        for p in (generated / MAVEN / "pytauri" / "debug").glob("*/*/*.aar")
        if p.parent.parent.name in {"pytauri-host", "tauri-android", *enabled}
    )
    dependencies = sorted({d for p in plugins for d in p.dependencies})
    lines = [
        "repositories {",
        "    exclusiveContent {  // these two groups are never looked for elsewhere",
        f'        forRepository {{ maven(rootProject.file("{GENERATED}/{MAVEN}")) }}',
        '        filter { includeGroup("pytauri.debug"); includeGroup("pytauri.release") }',
        "    }",
        "}",
        "dependencies {",
        *(
            f'    add("{variant}Implementation", "pytauri.{variant}:{name}:{version}")'
            for name, version in libraries
            for variant in ("debug", "release")
        ),
        *(f'    add("implementation", "{d}")' for d in dependencies),
        "}",
    ]
    write(generated / "app.gradle.kts", "\n".join(lines) + "\n")
    # read by the projects that the version 0.9.11 made
    write(generated / "settings.gradle", "")

    write(
        generated / "AndroidManifest.xml",
        merged_manifest(plugins, orientation=orientation),
    )


_ANDROID_NS = "http://schemas.android.com/apk/res/android"
_TOOLS_NS = "http://schemas.android.com/tools"


def merged_manifest(plugins: list[NativePlugin], *, orientation: str = "auto") -> str:
    """What the settings and the `plugins` need, that Gradle merges in the manifest of the app."""
    ET.register_namespace("android", _ANDROID_NS)
    ET.register_namespace("tools", _TOOLS_NS)
    name = f"{{{_ANDROID_NS}}}name"
    root = ET.Element("manifest")
    application = ET.Element("application")
    if screen := ORIENTATIONS[orientation]:
        activity = {
            name: ACTIVITY,
            f"{{{_ANDROID_NS}}}screenOrientation": screen,
            f"{{{_TOOLS_NS}}}replace": "android:screenOrientation",
        }
        ET.SubElement(application, "activity", activity)
    permissions = {v for p in plugins for v in p.permissions}
    for plugin in plugins:
        if plugin.manifest is None:
            continue
        for child in ET.fromstring(plugin.manifest):
            if child.tag == "application":
                application.extend(child)
            elif child.tag == "uses-permission":
                permissions.add(child.attrib[name])
            else:
                root.append(child)
    for value in sorted(permissions):
        ET.SubElement(root, "uses-permission", {name: value})
    # not required: the app stays available on devices without a camera, a gyroscope...
    for value in sorted({v for p in plugins for v in p.features}):
        required = {name: value, f"{{{_ANDROID_NS}}}required": "false"}
        ET.SubElement(root, "uses-feature", required)
    root.append(application)
    ET.indent(root, "    ")
    return ET.tostring(root, "unicode") + "\n"


_IGNORE_MARK = "# pytauri-next android: build outputs"
_IGNORED = (
    f"{HOST_DIR}/{GENERATED}/",
    f"{HOST_DIR}/.gradle/",
    f"{HOST_DIR}/.kotlin/",
    f"{HOST_DIR}/**/build/",
    f"{HOST_DIR}/app/src/main/jniLibs/",
)


def ignore_build_outputs(root: Path) -> bool:
    """List the host's build outputs in the project's `.gitignore`. Idempotent.

    Not in a `.gitignore` of the Android project: the sdist of the app (hatchling) only
    reads the root one. Without this, `pytauri-next build` would pack
    the APK's native libraries and Python root (hundreds of MB) into the sdist.
    """
    path = root / ".gitignore"
    text = path.read_text("utf-8") if path.is_file() else ""
    if _IGNORE_MARK in text:
        return False
    block = "\n".join((_IGNORE_MARK, *_IGNORED)) + "\n"
    path.write_text(
        text + ("\n" if text and not text.endswith("\n\n") else "") + block, "utf-8"
    )
    return True


_DENSITIES = {"mdpi": 1, "hdpi": 1.5, "xhdpi": 2, "xxhdpi": 3, "xxxhdpi": 4}

# Android crops an adaptive icon to its middle two thirds. With this inset, an icon drawn
# with the usual margins (about 80% of the image) fills the shape without touching its edge
_ADAPTIVE_ICON = """<?xml version="1.0" encoding="utf-8"?>
<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android">
  <background android:drawable="@color/ic_launcher_background"/>
  <foreground>
    <inset android:drawable="@mipmap/ic_launcher_foreground" android:inset="9%"/>
  </foreground>
</adaptive-icon>
"""


def icon_source(app_dir: Path) -> Path:
    """The first PNG of `bundle.icon` in `app.toml`, else the one of a new project."""
    config = app_config(app_dir)
    icons = [str(i) for i in config.get("bundle", {}).get("icon", [])]
    source = next((app_dir / i for i in icons if i.endswith(".png")), None)
    if source is not None and source.is_file():
        return source
    templates = Path(__file__).parent / "templates"
    return next(templates.glob("python/**/icons/icon.png"))


def set_icon(host: Path, app_dir: Path) -> bool:
    """Make the first PNG of `bundle.icon` (`app.toml`) the launcher icon of the app.

    Only when that image changed since the last time (`icon.sha256`): resources edited
    by hand in `src-android` are kept. Returns whether the icon was updated.
    """
    from PIL import Image  # noqa: PLC0415

    source = icon_source(app_dir)
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    stamp = host / "icon.sha256"
    if stamp.is_file() and stamp.read_text("utf-8").strip() == digest:
        return False
    image = Image.open(source).convert("RGBA")
    res = host / "app" / "src" / "main" / "res"
    for density, scale in _DENSITIES.items():
        directory = res / f"mipmap-{density}"
        directory.mkdir(parents=True, exist_ok=True)
        # 48 dp for a launcher icon, 108 for the foreground of an adaptive one
        for name, dp in (("ic_launcher", 48), ("ic_launcher_foreground", 108)):
            size = int(dp * scale)
            image.resize((size, size), Image.Resampling.LANCZOS).save(  # pyright: ignore[reportUnknownMemberType]
                directory / f"{name}.png"
            )
    (res / "mipmap-anydpi-v26" / "ic_launcher.xml").write_text(_ADAPTIVE_ICON, "utf-8")
    stamp.write_text(digest + "\n", "utf-8")
    return True


def gradle(host: Path, task: str, env: dict[str, str], *options: str) -> None:
    """Run a task of the Gradle project, which downloads Gradle the first time."""
    env = {**env, "JAVA_HOME": str(_need_java())}
    windows = sys.platform == "win32"
    # not executable once installed from a wheel
    wrapper = [str(host / "gradlew.bat")] if windows else ["sh", "gradlew"]
    result = subprocess.run([*wrapper, task, *options], cwd=host, env=env, check=False)
    if result.returncode != 0:
        raise AndroidError(
            f"`gradlew {task}` failed with exit code {result.returncode}"
        )


def build_host(
    host: Path,
    app: str,
    roots: dict[str, Path],
    native: list[NativePlugin],
    *,
    env: dict[str, str],
    release: bool,
    aab: bool,
    test_key: bool = False,
) -> Path:
    """Build the APK or AAB with the Python `roots` (architecture -> directory).

    `app`: `module:function`. `test_key`: sign a release build with the debug key, to try
    it on a device, when there is no release key in the environment.
    """
    jni = host / "app" / "src" / "main" / "jniLibs"
    # read by the native library (`crates/android-host`)
    config = {
        "main": app if ":" in app else f"{app}:main",
        "debug": not release,
        "plugins": {p.name: p.class_path for p in native},
    }
    for target, root in roots.items():
        (root / "pytauri.json").write_text(json.dumps(config), "utf-8")
        stage(root, ABIS[target], jni)
    for target, abi in ABIS.items():  # an architecture built before, not this time
        if target not in roots:
            shutil.rmtree(jni / abi.name, ignore_errors=True)
    # never a key left by a previous build: a test key must not sign a real release
    generated = host / GENERATED
    (generated / "keystore.properties").unlink(missing_ok=True)
    if release and not write_keystore_properties(generated, env) and test_key:
        write_keystore_properties(generated, _debug_key(env))
    suffix = "aab" if aab else "apk"
    kind = "release" if release else "debug"
    outputs = host / "app" / "build" / "outputs"
    # Gradle updates a package in place and leaves holes in it: 346 MB for 120 of content
    for previous in outputs.rglob(f"*-{kind}*.{suffix}"):
        previous.unlink()
    options = ["-Ppytauri.compress"] if release and not aab else []
    gradle(host, f"{'bundle' if aab else 'assemble'}{kind.capitalize()}", env, *options)
    found = sorted(outputs.rglob(f"*-{kind}*.{suffix}"))
    if not found:
        raise AndroidError(f"no {kind} .{suffix} produced under {outputs}")
    return found[-1]


def _debug_key(env: dict[str, str]) -> dict[str, str]:
    """The key Android Studio and Gradle sign debug builds with, made if missing."""
    path = Path(env["ANDROID_USER_HOME"]) / "debug.keystore"
    if not path.is_file():
        make_key(path, "androiddebugkey", "android", "CN=Android Debug,O=Android,C=US")
    return {
        "PYTAURI_ANDROID_KEYSTORE": str(path),
        "PYTAURI_ANDROID_KEYSTORE_PASSWORD": "android",
        "PYTAURI_ANDROID_KEY_ALIAS": "androiddebugkey",
        "PYTAURI_ANDROID_KEY_PASSWORD": "android",
    }


def make_key(path: Path, alias: str, password: str, name: str) -> None:
    """Create a keystore with one key, valid for 30 years (Google Play wants 25)."""
    keytool = str(_need_java() / "bin" / "keytool")
    if path.exists():
        raise AndroidError(
            f"{path} exists: a lost key cannot be replaced, remove it yourself"
        )
    path.parent.mkdir(parents=True, exist_ok=True)
    # the password goes through the environment: a command line is visible to others
    result = subprocess.run(
        [
            *(keytool, "-genkeypair", "-keystore", str(path), "-alias", alias),
            *("-storepass:env", "PYTAURI_KEY", "-keypass:env", "PYTAURI_KEY"),
            *("-keyalg", "RSA", "-keysize", "4096", "-validity", "10950"),
            *("-dname", name),
        ],
        env={**os.environ, "PYTAURI_KEY": password},
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        raise AndroidError(f"keytool failed: {result.stdout}{result.stderr}")
    path.chmod(0o600)


def adb(env: dict[str, str]) -> str:
    """The `adb` of the SDK, else the one on `PATH`."""
    name = "adb.exe" if sys.platform == "win32" else "adb"
    found = Path(env["ANDROID_HOME"]) / "platform-tools" / name
    return str(found) if found.is_file() else (shutil.which("adb") or "adb")


def find_adb() -> str:
    """`adb`, which can be installed without the rest of the SDK."""
    try:
        return adb(sdk_env())
    except AndroidError:
        if found := shutil.which("adb"):
            return found
        raise


def usb_device() -> str | None:
    """The serial of the only phone on a cable, whatever the emulators and the Wi-Fi."""
    result = subprocess.run(
        [find_adb(), "-d", "get-serialno"], capture_output=True, text=True, check=False
    )
    return result.stdout.strip() or None if result.returncode == 0 else None


class Device:
    """The device or emulator an app is developed on, through `adb`."""

    def __init__(self, package: str, serial: str | None = None) -> None:
        """`serial` defaults to `ANDROID_SERIAL`, else to the only device ready; `package` is the Android app."""
        self.package = package
        self._adb = find_adb()
        self.serial = serial or os.environ.get("ANDROID_SERIAL") or self._only_device()

    def _only_device(self) -> str:
        out = subprocess.run(
            [self._adb, "devices"], capture_output=True, text=True, check=False
        ).stdout
        ready = [
            line.split()[0]
            for line in out.splitlines()[1:]
            if line.split()[1:2] == ["device"]
        ]
        if len(ready) != 1:
            found = ", ".join(ready) or "none"
            raise AndroidError(
                f"several devices: {found}. Choose one with --device, or ANDROID_SERIAL"
                if ready
                else "no device: plug a phone with USB debugging, or start an emulator "
                "(`emulator -avd NAME -gpu host`)"
            )
        return ready[0]

    def command(self, *args: str) -> list[str]:
        """The command line of `adb <args>` for this device."""
        return [self._adb, "-s", self.serial, *args]

    def run(self, *args: str, data: bytes | None = None, check: bool = True) -> str:
        """Run `adb <args>`; returns its output."""
        result = subprocess.run(
            self.command(*args), input=data, capture_output=True, check=False
        )
        if check and result.returncode != 0:
            error = (result.stderr or result.stdout).decode("utf-8", "replace").strip()
            raise AndroidError(f"`adb {' '.join(args)}` failed: {error}")
        return result.stdout.decode("utf-8", "replace")

    def run_as(self, script: str, data: bytes | None = None, check: bool = True) -> str:
        """Run a shell script as the app, in its data dir (debug builds only)."""
        # quoted twice: `adb shell` joins its arguments and the device's shell splits them
        inner = shlex.quote(script)
        return self.run(
            "shell",
            "-T",
            f"run-as {self.package} sh -c {inner}",
            data=data,
            check=check,
        )

    def install(self, apk: Path) -> None:
        """Install or update the app, keeping its data."""
        try:
            self.run("install", "-r", str(apk))
        except AndroidError as e:
            raise AndroidError(self._why_not_installed(str(e))) from None

    def _why_not_installed(self, output: str) -> str:
        """What to do, instead of the errors of Android in Java."""
        if "INSTALL_FAILED_UPDATE_INCOMPATIBLE" in output:
            return (
                f"{self.package} is installed, signed with another key (a release?). "
                "Uninstall it first, which deletes its data: "
                f"adb -s {self.serial} uninstall {self.package}"
            )
        if re.search("INSUFFICIENT_STORAGE|not enough space", output):
            return "the device is full: remove some apps, and try again"
        if "INSTALL_FAILED_USER_RESTRICTED" in output:
            return (
                "the phone refused the app: turn on `Install via USB` in its Developer "
                "options, and accept on its screen"
            )
        if "INSTALL_FAILED_VERSION_DOWNGRADE" in output:
            return "the device has a newer version of the app: uninstall it first"
        code = re.search(r"INSTALL_\w+[^\n]*|\S*Exception: [^\n]*", output)
        return f"the app was not installed: {code[0] if code else output[-300:]}"

    def target(self) -> str:
        """Its architecture, as a target of tauri-cli."""
        name = self.run("shell", "getprop", "ro.product.cpu.abi").strip()
        for target, abi in ABIS.items():
            if abi.name == name:
                return target
        raise AndroidError(f"CPython 3.14 does not exist for this device ({name})")

    def installed_at(self) -> str:
        """When the installed app was last updated; empty if it is not installed."""
        out = self.run("shell", "dumpsys", "package", self.package, check=False)
        match = re.search(r"lastUpdateTime=(.+)", out)
        return match.group(1).strip() if match else ""

    def restart(self) -> None:
        """Stop the app, then start it."""
        self.stop()
        self.run("shell", "am", "start", "-n", f"{self.package}/{ACTIVITY}")

    def stop(self) -> None:
        """Stop the app."""
        self.run("shell", "am", "force-stop", self.package)

    def connected(self) -> bool:
        """Whether `adb` reaches it."""
        return self.run("get-state", check=False).strip() == "device"

    def running(self) -> bool:
        """Whether the app has a process."""
        return bool(self.run("shell", "pidof", self.package, check=False).strip())

    def end_dev(self) -> None:
        """Leave the dev mode: the app runs what is in its APK again."""
        self.run_as("rm -rf files/dev", check=False)

    def logcat(self) -> list[str]:
        """The command following the app's logs from now on: Python, host, webview, crashes."""
        return self.command(
            "logcat",
            "-T",
            "1",
            "-v",
            "brief",
            "python:V",
            "pytauri:V",
            "Tauri/Console:V",
            "AndroidRuntime:E",
            "libc:F",  # a crash in native code
            "*:S",
        )


def _is_native(path: Path) -> bool:
    """Whether a file is compiled into the APK: Kotlin, and what describes it."""
    return path.suffix == ".kt" or path.name == "plugin.toml"


def app_files(package_dir: Path) -> list[Path]:
    """The files of the app's package copied to the device: all but the built frontend."""
    return [
        path
        for path in sorted(package_dir.rglob("*"))
        if path.is_file()
        and "__pycache__" not in path.parts
        and path.relative_to(package_dir).parts[0] != "frontend"
        and not _is_native(path)
    ]


def tar(files: dict[str, bytes]) -> bytes:
    """A tar archive of `files` (name -> content)."""
    buffer = io.BytesIO()
    # not the default format, whose long names the `tar` of Android refuses
    with tarfile.open(fileobj=buffer, mode="w", format=tarfile.GNU_FORMAT) as archive:
        for name, content in files.items():
            info = tarfile.TarInfo(name)
            info.size = len(content)
            info.mtime = int(time.time())
            archive.addfile(info, io.BytesIO(content))
    return buffer.getvalue()


def dev_files(package_dir: Path, env: dict[str, str]) -> dict[str, bytes]:
    """`files/dev` on the device: the runner, its environment and the app's sources."""
    here = Path(__file__).parent
    files = {
        "main.py": (here / "_android_dev.py").read_bytes(),
        "env.json": json.dumps(env).encode(),
        "changes": b"",
        "pytauri_next_cli/__init__.py": b"",
        "pytauri_next_cli/_runner.py": (here / "_runner.py").read_bytes(),
        "pytauri_next_cli/_hot_reload.py": (here / "_hot_reload.py").read_bytes(),
        "pytauri_next_cli/_red_screen.py": (here / "_red_screen.py").read_bytes(),
    }
    for path in app_files(package_dir):
        files[path.relative_to(package_dir.parent).as_posix()] = path.read_bytes()
    return files


def push_dev(device: Device, package_dir: Path, env: dict[str, str]) -> None:
    """Replace `files/dev` on the device: the next start of the app runs it."""
    device.run_as(
        "rm -rf files/dev && mkdir -p files/dev && tar -x -f - -C files/dev",
        data=tar(dev_files(package_dir, env)),
    )


def push_changes(device: Device, package_dir: Path, paths: list[Path]) -> None:
    """Copy the changed files to the device, then tell the app to reload the `.py`."""

    def name(path: Path) -> str:
        return path.relative_to(package_dir.parent).as_posix()

    files = {name(p): p.read_bytes() for p in paths if p.is_file()}
    gone = [name(p) for p in paths if not p.exists()]
    if gone:
        quoted = " ".join(shlex.quote(f"files/dev/{n}") for n in gone)
        device.run_as(f"rm -rf {quoted}")
    if files:
        device.run_as("tar -x -f - -C files/dev", data=tar(files))
    modules = [n for n in files if n.endswith(".py")]
    if modules:
        push_message(device, modules)


def push_message(device: Device, message: Any) -> None:
    """Add a line for `Changes`: the modules to reload, or an error to show."""
    line = json.dumps(message) + "\n"
    device.run_as("cat >> files/dev/changes", data=line.encode())


def push_packages(device: Device, site: Path | None) -> None:
    """Replace the packages that are not in the APK; `None`: the APK has them all."""
    device.run_as("rm -rf files/dev-site && mkdir -p files/dev-site")
    if site is not None:
        files = {
            p.relative_to(site).as_posix(): p.read_bytes()
            for p in site.rglob("*")
            if p.is_file()
        }
        device.run_as("tar -x -f - -C files/dev-site", data=tar(files))


def build_fingerprint(
    root: Path, app_dir: Path, wheels: list[Path], pytauri_src: Path | None
) -> str:
    """What the dev APK is built from, but the app's code, its frontend and its packages.

    `android dev` copies these to the device: the APK is only built again when a Kotlin
    file, a plugin of `app.toml`, the Android project or pytauri itself (a checkout) changes.
    """
    host = root / HOST_DIR
    paths = [host / "build.gradle.kts", host / "app" / "build.gradle.kts"]
    paths += sorted((host / "app" / "src" / "main" / "java").rglob("*.kt"))
    paths += sorted((host / "app" / "src" / "main" / "res").rglob("*"))
    paths += sorted(p for p in app_dir.rglob("*") if _is_native(p))
    for directory in wheels:
        paths += sorted(directory.glob("*.whl"))
    if pytauri_src is not None:
        paths += sorted((pytauri_src / SRC_WHEELS).glob("*.whl"))
        paths += sorted((pytauri_src / "python/pytauri/src").rglob("*.py"))
    config = app_config(app_dir) if (app_dir / "app.toml").is_file() else {}
    windows = config.get("app", {}).get("windows", [])
    used = {
        **{
            k: config.get(k)
            for k in ("identifier", "productName", "version", "plugins")
        },
        "icon": config.get("bundle", {}).get("icon"),
        "color": windows[0].get("backgroundColor") if windows else None,
        "settings": str(settings(root)),
    }
    return digest(used, paths)


def digest(used: dict[str, Any], paths: list[Path]) -> str:
    """A hash of the values `used`, and of the content of the files `paths`."""
    result = hashlib.sha256(json.dumps(used, sort_keys=True, default=str).encode())
    for path in paths:
        if path.is_file() and "__pycache__" not in path.parts:
            result.update(f"{path}\0".encode())
            result.update(hashlib.sha256(path.read_bytes()).digest())
    return result.hexdigest()
