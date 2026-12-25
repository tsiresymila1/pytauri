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
import tempfile
import time
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from pytauri_next_cli._android_python import (
    ABIS,
    CACHE,
    AndroidError,
    pyo3_env,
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


# --- apps without Rust (`pytauri_wheel`): the generated Android host ------------

HOST_DIR = "src-android"
"""The generated Android host of an app, next to its `pyproject.toml`."""
REPO_URL = "https://github.com/tsiresymila1/pytauri"
_PYTAURI_CRATES = {
    "pytauri-next": "crates/pytauri",
    "pytauri-next-core": "crates/pytauri-core",
    "tauri-plugin-pytauri-next": "crates/tauri-plugin-pytauri",
    "pytauri-next-pyo3-utils": "crates/pyo3-utils",
}


def find_pytauri_src(start: Path) -> Path | None:
    """The pytauri-next repository: `PYTAURI_NEXT_SRC`, or a parent of `start`."""
    env = os.environ.get("PYTAURI_NEXT_SRC")
    if env:
        return Path(env).resolve()
    for d in (start.resolve(), *start.resolve().parents):
        if (d / "python" / "pytauri-wheel" / "Cargo.toml").is_file():
            return d
    return None


def _default_sdk() -> Path:
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Android" / "sdk"
    if sys.platform == "win32":
        return Path(os.environ.get("LOCALAPPDATA", "")) / "Android" / "Sdk"
    return Path.home() / "Android" / "Sdk"


def sdk_env() -> dict[str, str]:
    """The environment with `ANDROID_HOME`, `NDK_HOME` and the shared build cache."""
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
    ndk = env.get("NDK_HOME") or env.get("ANDROID_NDK_HOME")
    if not ndk:
        versions = sorted(
            (p for p in (Path(sdk) / "ndk").glob("*") if p.is_dir()),
            key=lambda p: [int(x) if x.isdigit() else 0 for x in p.name.split(".")],
        )
        if not versions:
            raise AndroidError(
                f"no NDK in {Path(sdk) / 'ndk'}: install one with sdkmanager, or set NDK_HOME"
            )
        ndk = str(versions[-1])
    env["NDK_HOME"] = env["ANDROID_NDK_HOME"] = ndk
    # one Rust build for all the apps: only the host itself differs
    env.setdefault("CARGO_TARGET_DIR", str(CACHE / "target"))
    return env


def app_config(app_dir: Path) -> dict[str, Any]:
    """`app.toml` of the app."""
    return tomllib.loads((app_dir / "app.toml").read_text("utf-8"))


def _rel(path: Path, start: Path) -> str:
    return Path(os.path.relpath(path, start)).as_posix()


# plugin -> version, those that exist on Android. The others are left out of the app
PLUGINS = {
    "clipboard-manager": "2.3",
    "deep-link": "2.4",
    "dialog": "2.3",
    "fs": "2.4.4",  # the first one that builds with the current Gradle plugin
    "http": "2.5",
    "notification": "2.3",
    "opener": "2.5",
    "os": "2.3",
    "persisted-scope": "2.3",
    "process": "2.3",
    "shell": "2.3",
    "upload": "2.3",
    "websocket": "2.4",
}


def _write(path: Path, text: str) -> None:
    """Write `path` if it changes: cargo and Gradle rebuild what has a new date."""
    if not path.is_file() or path.read_text("utf-8") != text:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, "utf-8")


def sync_host(  # noqa: C901
    root: Path,
    app_dir: Path,
    app: str,
    *,
    pytauri_src: Path | None = None,
    native: list[NativePlugin] | None = None,
) -> Path:
    """Generate `src-android/`, the Tauri app that embeds CPython and runs `app`.

    `app_dir` holds `app.toml`: the host follows its name, version, icon and plugins.
    The Rust crates come from `pytauri_src` (a checkout), else from the git repository.
    `native`: the Kotlin plugins, `None` to leave them as they are. Everything is written
    again when it changes; `gen/android` is made once, by `cargo tauri android init`.
    """
    config = app_config(app_dir)
    identifier = config.get("identifier")
    if not isinstance(identifier, str):
        raise AndroidError(f"no `identifier` in {app_dir / 'app.toml'}")
    host = root / HOST_DIR
    module = app.split(":")[0].split(".")[0]
    crate = f"{module.replace('_', '-')}-android"
    enabled = [name for name in PLUGINS if name in config.get("plugins", {})]

    def source(path: str) -> str:
        if pytauri_src is None:
            return f'git = "{REPO_URL}", branch = "main"'
        return f'path = "{_rel(pytauri_src / path, host)}"'

    features = ", ".join(json.dumps(f"plugin-{name}") for name in enabled)
    icons = [
        i for i in config.get("bundle", {}).get("icon", []) if str(i).endswith(".png")
    ]
    frontend = config.get("build", {}).get("frontendDist", "frontend")
    values = {
        "title": str(config.get("productName", module)),
        "version": str(config.get("version", "0.1.0")),
        "identifier": identifier,
        "app": app,
        "crate": crate,
        "crate_lib": crate.replace("-", "_") + "_lib",
        "frontend_dist": _rel(app_dir / frontend, host),
        "icons": ", ".join(json.dumps(_rel(app_dir / i, host)) for i in icons),
        "pytauri_wheel_dep": f"{{ {source('python/pytauri-wheel')}, "
        f"default-features = false, features = [{features}] }}",
        "plugins": "".join(f'tauri-plugin-{n} = "{PLUGINS[n]}"\n' for n in enabled),
        "patches": "\n".join(
            f"{name} = {{ {source(path)} }}" for name, path in _PYTAURI_CRATES.items()
        ),
    }
    template = Path(__file__).parent / "templates" / "android-host"
    for path in sorted(p for p in template.rglob("*") if p.is_file()):
        if "__pycache__" in path.parts:
            continue
        text = path.read_text("utf-8")
        target = host / path.relative_to(template)
        if path.suffix == ".tmpl":
            target = target.with_suffix("")
            for key, value in values.items():
                text = text.replace("{{" + key + "}}", value)
        _write(target, text)
    _write(host / "app-main.txt", app + "\n")
    _write(host / ".gitignore", "/target\n")
    ignore_build_outputs(root)
    plugins_rs = host / "native-plugins.rs"
    if native is not None or not plugins_rs.is_file():
        entries = "".join(
            f'    ("{p.name}", "{p.package}", "{p.class_name}"),\n'
            for p in native or []
        )
        _write(plugins_rs, f"const PLUGINS: &[(&str, &str, &str)] = &[\n{entries}];\n")
    # the versions pytauri-next is tested with
    lock = None if pytauri_src is None else pytauri_src / "Cargo.lock"
    if lock is not None and lock.is_file() and not (host / "Cargo.lock").is_file():
        shutil.copy2(lock, host / "Cargo.lock")
    gen = host / "gen" / "android"
    if not gen.is_dir():
        run_tauri(host, ["init", "--skip-targets-install"], env=sdk_env())
    patch_gradle(gen / "app" / "build.gradle.kts")
    patch_native(gen / "app")
    write_activity(gen, config, edge_to_edge=settings(root).edge_to_edge)
    if native is not None:
        write_native(gen / "app", native)
    return host


_ACTIVITY_MARK = "// Generated by pytauri-next. To write your own: remove this line"


def write_activity(gen: Path, config: dict[str, Any], *, edge_to_edge: bool) -> None:
    """The Android activity: the page between the system bars, and above the keyboard.

    Android draws apps under its bars, and keeps for itself the taps made there.
    The bars take the `backgroundColor` of the first window of `app.toml`.
    """
    package = application_id(gen)
    java = gen / "app" / "src" / "main" / "java"
    path = java.joinpath(*package.split("."), "MainActivity.kt")
    if path.is_file():
        text = path.read_text("utf-8")
        # Tauri's own only calls `enableEdgeToEdge()`
        body = re.sub(r"^(package|import) .*$", "", text, flags=re.MULTILINE)
        if _ACTIVITY_MARK not in text and len(body.split()) > 15:
            return
    windows = config.get("app", {}).get("windows", [])
    color = str(windows[0].get("backgroundColor", "")) if windows else ""
    values = {
        "package": package,
        "color": f'"{color}"' if re.fullmatch(r"#[0-9a-fA-F]{6}", color) else "null",
        "edge_to_edge": "true" if edge_to_edge else "false",
    }
    text = (Path(__file__).parent / "templates" / "MainActivity.kt").read_text("utf-8")
    for key, value in values.items():
        text = text.replace("{{" + key + "}}", value)
    _write(path, f"{_ACTIVITY_MARK}\n{text}")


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

    @property
    def package(self) -> str:
        """The Kotlin package of the class."""
        return self.class_path.rpartition(".")[0]

    @property
    def class_name(self) -> str:
        """The class without its package."""
        return self.class_path.rpartition(".")[2]


_IDENTIFIER = r"[A-Za-z_][A-Za-z0-9_]*"
_NATIVE_KEYS = {
    "name": r"[a-z][a-z0-9-]*",
    "class": rf"{_IDENTIFIER}(\.{_IDENTIFIER})+",
}
_NATIVE_LISTS = {
    "permissions": r"[A-Za-z0-9_.]+",
    "features": r"[A-Za-z0-9_.]+",
    "dependencies": r"[A-Za-z0-9_.:@+-]+",
}


def find_native(site: Path) -> list[NativePlugin]:
    """The Kotlin plugins of the packages in `site`."""
    found: dict[str, NativePlugin] = {}
    for path in sorted(site.glob("**/android/plugin.toml")):
        data = tomllib.loads(path.read_text("utf-8"))
        unknown = sorted(set(data) - set(_NATIVE_KEYS) - set(_NATIVE_LISTS))
        if unknown:
            raise AndroidError(f"{path}: unknown settings {unknown}")
        # they are written in Rust, Gradle and XML files
        for key, pattern in _NATIVE_KEYS.items():
            if not re.fullmatch(pattern, str(data.get(key, ""))):
                raise AndroidError(f"{path}: `{key}` is missing or invalid")
        for key, pattern in _NATIVE_LISTS.items():
            for value in data.get(key, []):
                if not re.fullmatch(pattern, str(value)):
                    raise AndroidError(f"{path}: invalid value in `{key}`: {value!r}")
        sources = sorted(path.parent.rglob("*.kt"))
        if not sources:
            raise AndroidError(f"{path}: no Kotlin file next to it")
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
        )
    return list(found.values())


_NATIVE_MARK = "// pytauri-next: Kotlin plugins"
_NATIVE_GRADLE = f"""
{_NATIVE_MARK}
android.sourceSets.getByName("main").java.srcDir("src/pytauri/java")
apply(from = file("pytauri.build.gradle.kts"))
"""
_SDK_MARK = "// pytauri-next: one compileSdk"
_SDK_GRADLE = f"""
{_SDK_MARK}
// The Android libraries of the Tauri plugins name older ones than their dependencies need
subprojects {{
    afterEvaluate {{
        (extensions.findByName("android") as? com.android.build.gradle.LibraryExtension)
            ?.compileSdkVersion(@SDK@)
    }}
}}
"""
_MANIFEST = re.compile(
    r"\n    <!-- pytauri-next: Kotlin plugins -->.*?<!-- /pytauri-next -->\n",
    re.DOTALL,
)


def patch_native(app: Path) -> None:
    """Make the Gradle module `app` compile Kotlin plugins, and Tauri's. Idempotent."""
    gradle = app / "build.gradle.kts"
    text = gradle.read_text("utf-8")
    if _NATIVE_MARK not in text:
        gradle.write_text(text.rstrip() + "\n" + _NATIVE_GRADLE, "utf-8")
    project = app.parent / "build.gradle.kts"
    top = project.read_text("utf-8")
    sdk = re.search(r"compileSdk\s*=\s*(\d+)", text)
    if _SDK_MARK not in top and sdk is not None:
        block = _SDK_GRADLE.replace("@SDK@", sdk.group(1))
        project.write_text(top.rstrip() + "\n" + block, "utf-8")
    if not (app / "pytauri.build.gradle.kts").is_file():
        write_native(app, [])


def write_native(app: Path, plugins: list[NativePlugin]) -> None:
    """Copy the Kotlin files of `plugins`, their dependencies and permissions."""
    java = app / "src" / "pytauri" / "java"
    wanted = {java / p.name / s.name: s for p in plugins for s in p.sources}
    for old in list(java.rglob("*.kt")):
        if old not in wanted:
            old.unlink()
    java.mkdir(parents=True, exist_ok=True)
    for target, source in wanted.items():
        _write(target, source.read_text("utf-8"))
    dependencies = sorted({d for p in plugins for d in p.dependencies})
    lines = [
        "// Generated by `pytauri-next android`: dependencies of the Kotlin plugins"
    ]
    if dependencies:
        lines += ["val implementation by configurations", "dependencies {"]
        lines += [f'    implementation("{d}")' for d in dependencies]
        lines += ["}"]
    _write(app / "pytauri.build.gradle.kts", "\n".join(lines) + "\n")

    manifest = app / "src" / "main" / "AndroidManifest.xml"
    text = _MANIFEST.sub("", manifest.read_text("utf-8"))
    permissions = sorted({v for p in plugins for v in p.permissions})
    features = sorted({v for p in plugins for v in p.features})
    entries = [f'    <uses-permission android:name="{v}" />' for v in permissions]
    # not required: the app stays available on devices without a camera, a gyroscope...
    entries += [
        f'    <uses-feature android:name="{v}" android:required="false" />'
        for v in features
    ]
    if entries:
        lines = "\n".join(entries)
        block = (
            "\n    <!-- pytauri-next: Kotlin plugins -->\n"
            f"{lines}\n    <!-- /pytauri-next -->\n"
        )
        text = text.replace("\n    <application", f"{block}\n    <application", 1)
    _write(manifest, text)


_IGNORE_MARK = "# pytauri-next android: build outputs"
_IGNORED = (
    f"{HOST_DIR}/target/",
    f"{HOST_DIR}/gen/android/.gradle/",
    f"{HOST_DIR}/gen/android/**/build/",
    f"{HOST_DIR}/gen/android/app/src/main/jniLibs/",
    f"{HOST_DIR}/gen/android/app/src/main/assets/",
)


def ignore_build_outputs(root: Path) -> bool:
    """List the host's build outputs in the project's `.gitignore`. Idempotent.

    Git also reads the `.gitignore` files of `gen/android`, but the sdist of the app
    (hatchling) only reads the project's: without this, `pytauri-next build` would pack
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


def set_icon(host: Path, app_dir: Path) -> bool:
    """Make the first PNG of `bundle.icon` (`app.toml`) the launcher icon of the app.

    Only when that image changed since the last time (`icon.sha256`): resources edited
    by hand in `gen/android` are kept. Returns whether the icon was updated.
    """
    config = app_config(app_dir)
    icons = [str(i) for i in config.get("bundle", {}).get("icon", [])]
    source = next((app_dir / i for i in icons if i.endswith(".png")), None)
    if source is None or not source.is_file():
        return False
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    stamp = host / "icon.sha256"
    if stamp.is_file() and stamp.read_text("utf-8").strip() == digest:
        return False
    # every platform's icons are generated: keep those of Android only
    with tempfile.TemporaryDirectory() as tmp:
        run_cargo_tauri(host, ["icon", str(source.resolve()), "-o", tmp])
        res = host / "gen" / "android" / "app" / "src" / "main" / "res"
        shutil.copytree(Path(tmp) / "android", res, dirs_exist_ok=True)
    (res / "mipmap-anydpi-v26" / "ic_launcher.xml").write_text(_ADAPTIVE_ICON, "utf-8")
    stamp.write_text(digest + "\n", "utf-8")
    return True


def application_id(gen_dir: Path) -> str:
    """The Android package of the app, from the generated Gradle project."""
    text = (gen_dir / "app" / "build.gradle.kts").read_text("utf-8")
    match = re.search(r'applicationId\s*=\s*"([^"]+)"', text)
    if match is None:
        raise AndroidError(
            f"no applicationId in {gen_dir / 'app' / 'build.gradle.kts'}"
        )
    return match.group(1)


def build_host(  # noqa: C901
    host: Path,
    roots: dict[str, Path],
    *,
    env: dict[str, str],
    release: bool,
    aab: bool,
    test_key: bool = False,
) -> Path:
    """Build the APK or AAB with the Python `roots` (tauri target -> directory).

    `test_key`: sign a release build with the debug key, to try it on a device, when
    there is no release key in the environment.
    """
    gen = host / "gen" / "android"
    main = gen / "app" / "src" / "main"
    shutil.rmtree(main / "assets", ignore_errors=True)  # of the previous versions
    for target, root in roots.items():
        stage(root, ABIS[target], main / "jniLibs")
    for target, abi in ABIS.items():  # an architecture built before, not this time
        if target not in roots:
            shutil.rmtree(main / "jniLibs" / abi.name, ignore_errors=True)
    # never a key left by a previous build: a test key must not sign a real release
    (gen / "keystore.properties").unlink(missing_ok=True)
    if release and not write_keystore_properties(gen, env) and test_key:
        write_keystore_properties(gen, _debug_key())
    suffix = "aab" if aab else "apk"
    args = ["build", f"--{suffix}"]
    for target in roots:
        args += ["--target", target]
    if not release:
        args.append("--debug")
    kind = "release" if release else "debug"
    # Gradle updates a package in place and leaves holes in it: 346 MB for 120 of content
    for previous in (gen / "app" / "build" / "outputs").rglob(f"*-{kind}*.{suffix}"):
        previous.unlink()
    env = pyo3_env(env, [ABIS[target] for target in roots])
    # written by the build script of `tauri`, which does not run again for another app
    # with the same Rust build (`CARGO_TARGET_DIR`)
    if not list((main / "java").rglob("generated/TauriActivity.kt")):
        for target in roots:
            subprocess.run(
                [
                    *("cargo", "clean", "-q", "-p", "tauri"),
                    *("--target", ABIS[target].triple),
                    *(["--release"] if release else []),
                ],
                cwd=host,
                env=env,
                check=False,
            )
    run_tauri(host, args, env=env)
    found = sorted(
        gen.rglob(f"*-{kind}*.{suffix}"),
        key=lambda p: p.stat().st_mtime,
    )
    if not found:
        raise AndroidError(f"no {kind} .{suffix} produced under {gen}")
    return found[-1]


def _debug_key() -> dict[str, str]:
    """The key Android Studio and Gradle sign debug builds with, made if missing."""
    path = Path.home() / ".android" / "debug.keystore"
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
    home = os.environ.get("JAVA_HOME")
    keytool = str(Path(home) / "bin" / "keytool") if home else shutil.which("keytool")
    if keytool is None:
        raise AndroidError("keytool not found: install a JDK, or set JAVA_HOME")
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


class Device:
    """The device or emulator an app is developed on, through `adb`."""

    def __init__(self, package: str, serial: str | None = None) -> None:
        """`serial` defaults to the only device ready; `package` is the Android app."""
        self.package = package
        self._adb = adb(sdk_env())
        self.serial = serial or self._only_device()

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
                f"one device or emulator is needed, found: {found}. "
                "Start one (`emulator -avd NAME -gpu host`), or choose with --device"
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
            if "INSTALL_FAILED_UPDATE_INCOMPATIBLE" not in str(e):
                raise
            raise AndroidError(
                f"{self.package} is installed, signed with another key (a release?). "
                "Uninstall it first, which deletes its data: "
                f"adb -s {self.serial} uninstall {self.package}"
            ) from None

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
        # the activity of the Gradle project generated by Tauri
        self.run("shell", "am", "start", "-n", f"{self.package}/.MainActivity")

    def stop(self) -> None:
        """Stop the app."""
        self.run("shell", "am", "force-stop", self.package)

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
    with tarfile.open(fileobj=buffer, mode="w") as archive:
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
    """Copy the changed `.py` files to the device, then tell the app to reload them."""
    files = {
        p.relative_to(package_dir.parent).as_posix(): p.read_bytes()
        for p in paths
        if p.is_file()
    }
    if not files:
        return  # deleted: nothing to reload
    device.run_as("tar -x -f - -C files/dev", data=tar(files))
    device.run_as(
        "cat >> files/dev/changes", data=(json.dumps(list(files)) + "\n").encode()
    )


def build_fingerprint(
    root: Path, app_dir: Path, wheels: list[Path], pytauri_src: Path | None
) -> str:
    """What the dev APK is built from, the app's own Python and frontend excepted.

    `android dev` copies the app's sources to the device: the APK is only built again
    when a dependency, a Kotlin file, the host or pytauri itself (a checkout) changes.
    """
    host = root / HOST_DIR
    app = host / "gen" / "android" / "app"
    paths = [root / "pyproject.toml", root / "uv.lock"]
    paths += [host / "Cargo.toml", host / "Cargo.lock", host / "tauri.conf.json"]
    paths += sorted((host / "src").rglob("*"))
    paths += sorted(app.glob("*.kts"))
    paths += sorted((app / "src" / "main" / "java").rglob("*.kt"))
    paths += sorted((app / "src" / "main" / "res").rglob("*"))
    paths += sorted(p for p in app_dir.rglob("*") if _is_native(p))
    for directory in wheels:
        paths += sorted(directory.glob("*.whl"))
    if pytauri_src is not None:
        crates = [*_PYTAURI_CRATES.values(), "python/pytauri-wheel"]
        for crate in crates:
            paths += [pytauri_src / crate / "Cargo.toml"]
            paths += sorted((pytauri_src / crate / "src").rglob("*.rs"))
        for source in ("python/pytauri/src", "python/pytauri-wheel/python"):
            paths += sorted((pytauri_src / source).rglob("*.py"))
    digest = hashlib.sha256()
    for path in paths:
        if path.is_file() and "__pycache__" not in path.parts:
            digest.update(f"{path}\0".encode())
            digest.update(hashlib.sha256(path.read_bytes()).digest())
    return digest.hexdigest()
