#!/usr/bin/env python3
"""Build the Android wheels of `pytauri-next-wheel`, the only step that needs Rust.

    python scripts/android/build_host.py [--target aarch64] [--target x86_64]

into `target/android-wheels/`. They hold what an app without Rust is made of:

- the Python side of `pytauri_wheel`, like the wheels of the other systems;
- `libpytauri_host.so` (`crates/android-host`): Tauri, the plugins, `pytauri_wheel.ext_mod`;
- the Kotlin side of Tauri, of its plugins and of `crates/android-host/java`, compiled: a
  Maven repository of `.aar` files, always of the versions built in that library.

`pytauri-next android` installs one in the app, then only runs Gradle. It uses the wheels
built here, and not those of PyPI, when `PYTAURI_NEXT_SRC` is this directory.

Needs Rust with the targets (`rustup target add aarch64-linux-android x86_64-linux-android`),
the Android SDK and NDK, Java 17, and uv.
"""

import argparse
import base64
import hashlib
import json
import shutil
import subprocess
import sys
import tarfile
import tempfile
import zipfile
from pathlib import Path

import tomllib

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "python" / "pytauri-next-cli" / "src"))

from pytauri_next_cli import _android_python, android  # noqa: E402

HOST = ROOT / "crates" / "android-host"
OUT = ROOT / _android_python.SRC_WHEELS
# of the activity; the API for the plugins is the package `pytauri`
PACKAGE = android.ACTIVITY.rpartition(".")[0]
PREFIX = "pytauri_wheel/_android"


def compile_host(abi: _android_python.Abi, java: Path) -> bytes:
    """Build `libpytauri_host.so`; Tauri writes its activity (Kotlin) into `java`."""
    prefix = _android_python.python_prefix(abi)
    env = _android_python.cross_env(android.sdk_env(), abi, prefix)
    env |= {
        "WRY_ANDROID_PACKAGE": PACKAGE,
        "WRY_ANDROID_LIBRARY": "pytauri_host",
        "WRY_ANDROID_KOTLIN_FILES_OUT_DIR": str(java),
        "CARGO_TARGET_DIR": str(HOST / "target"),
    }
    cargo = ["cargo", "build", "--locked", "--release", "--target", abi.triple]
    # their build scripts write the Kotlin files: they must run
    clean = ["cargo", "clean", "-q", "--release", "--target", abi.triple]
    subprocess.run([*clean, "-p", "wry", "-p", "tauri"], cwd=HOST, env=env, check=True)
    subprocess.run(cargo, cwd=HOST, env=env, check=True)
    built = HOST / "target" / abi.triple / "release" / "libpytauri_host.so"
    return built.read_bytes()


def kotlin_modules() -> dict[str, bytes]:
    """The Gradle projects of Tauri and its plugins, from the sources cargo built."""
    metadata = json.loads(
        subprocess.run(
            [
                *("cargo", "metadata", "--locked", "--format-version", "1"),
                *("--filter-platform", "aarch64-linux-android"),
            ],
            cwd=HOST,
            capture_output=True,
            check=True,
        ).stdout
    )
    files: dict[str, bytes] = {}
    for package in metadata["packages"]:
        name = package["name"]
        path = Path(package["manifest_path"]).parent
        if name == "tauri":
            name, path = "tauri-android", path / "mobile" / "android"
        elif name.startswith("tauri-plugin-"):
            path /= "android"
        else:
            continue
        for file in sorted(path.rglob("*")):
            rel = file.relative_to(path)
            skip = {".tauri", ".gradle", "build", "test", "androidTest"}
            if file.is_file() and not skip & set(rel.parts):
                files[f"{name}/{rel.as_posix()}"] = file.read_bytes()
    assert any(f.startswith("tauri-android/") for f in files)
    return files


def libraries(generated: dict[str, bytes], version: str) -> dict[str, bytes]:
    """Compile the Kotlin side; `generated`: the activity of Tauri, for `compile_host`.

    In two variants: those of a debug build of the app write more in its log.
    """
    logger = generated["Logger.kt"]
    # an app has its own `BuildConfig` in this package
    assert logger.count(b"BuildConfig.DEBUG") == 1
    logger = logger.replace(b"BuildConfig.DEBUG", b"pytauri.runtime.BuildConfig.DEBUG")
    source = "pytauri-host/src/main/java"
    files = {
        **kotlin_modules(),
        "pytauri-host/build.gradle.kts": (
            HOST / "gradle" / "host.gradle.kts"
        ).read_bytes(),
        **{f"{source}/{name}": data for name, data in generated.items()},
        f"{source}/Logger.kt": logger,
        **{
            f"{source}/{p.relative_to(HOST / 'java').as_posix()}": p.read_bytes()
            for p in (HOST / "java").rglob("*.kt")
        },
    }
    with tempfile.TemporaryDirectory() as tmp:
        project, repo = Path(tmp).resolve() / "project", Path(tmp).resolve() / "repo"
        # the Gradle, Android and Kotlin versions of the apps
        shutil.copytree(android.TEMPLATE, project)
        shutil.rmtree(project / "app")
        for name, data in files.items():
            path = project / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        names = sorted({name.partition("/")[0] for name in files})
        (project / "settings.gradle").write_text(
            "".join(f"include ':{name}'\n" for name in names), "utf-8"
        )
        with (project / "build.gradle.kts").open("a", encoding="utf-8") as gradle:
            gradle.write((HOST / "gradle" / "libraries.gradle.kts").read_text("utf-8"))
        options = [f"-Prepo={repo}", f"-PlibraryVersion={version}"]
        android.gradle(
            project, "publish", android.sdk_env(), "--no-configuration-cache", *options
        )
        built = {
            f"{android.MAVEN}/{p.relative_to(repo).as_posix()}": p.read_bytes()
            for p in sorted(repo.rglob("*"))
            if p.is_file()
        }
    assert len(built) == 4 * len(names), sorted(built)  # .aar, .pom; debug, release
    return built


def python_files() -> tuple[dict[str, bytes], str]:
    """`pytauri_wheel` and its metadata, as in the sdist; and the version."""
    files: dict[str, bytes] = {}
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(
            [
                *("uv", "build", "--package", "pytauri-next-wheel", "--no-sources"),
                *("--sdist", "--out-dir", tmp),
            ],
            cwd=ROOT,
            check=True,
        )
        with tarfile.open(next(Path(tmp).glob("*.tar.gz"))) as tar:
            for member in tar.getmembers():
                _, _, name = member.name.partition("/")
                data = tar.extractfile(member)
                if data is None:
                    continue
                if name.startswith("python/pytauri_wheel/"):
                    files[name.removeprefix("python/")] = data.read()
                elif name == "PKG-INFO":
                    files["METADATA"] = data.read()
    version = next(
        line.removeprefix("Version: ")
        for line in files["METADATA"].decode().splitlines()
        if line.startswith("Version: ")
    )
    info = f"pytauri_next_wheel-{version}.dist-info"
    files[f"{info}/METADATA"] = files.pop("METADATA")
    # not the group `pytauri`: the native module is in the app itself
    group = "pytauri_next.plugins"
    text = (ROOT / "python/pytauri-wheel/pyproject.toml").read_text("utf-8")
    plugins = tomllib.loads(text)["project"]["entry-points"][group]
    entries = [f"[{group}]", *(f"{k} = {v}" for k, v in plugins.items()), ""]
    files[f"{info}/entry_points.txt"] = "\n".join(entries).encode()
    return files, version


def write_wheel(
    abi: _android_python.Abi, files: dict[str, bytes], version: str
) -> Path:
    """Write the wheel of `abi`."""
    tag = f"cp314-cp314-{abi.tag}"
    info = f"pytauri_next_wheel-{version}.dist-info"
    files = {
        **files,
        f"{info}/WHEEL": (
            "Wheel-Version: 1.0\nGenerator: build_host.py\n"
            f"Root-Is-Purelib: false\nTag: {tag}\n"
        ).encode(),
    }
    lines = [
        f"{name},sha256="
        f"{base64.urlsafe_b64encode(hashlib.sha256(data).digest()).rstrip(b'=').decode()}"
        f",{len(data)}"
        for name, data in files.items()
    ]
    files[f"{info}/RECORD"] = "\n".join([*lines, f"{info}/RECORD,,\n"]).encode()
    OUT.mkdir(parents=True, exist_ok=True)
    wheel = OUT / f"pytauri_next_wheel-{version}-{tag}.whl"
    with zipfile.ZipFile(wheel, "w", zipfile.ZIP_DEFLATED) as z:
        for name, data in files.items():
            z.writestr(name, data)
    return wheel


def main() -> None:
    """Build a wheel for each target."""
    parser = argparse.ArgumentParser(description="Build the Android wheels")
    parser.add_argument(
        "--target", action="append", choices=sorted(_android_python.ABIS)
    )
    targets = parser.parse_args().target or sorted(_android_python.ABIS)
    python, version = python_files()
    kotlin: dict[str, bytes] = {}
    for target in targets:
        abi = _android_python.ABIS[target]
        with tempfile.TemporaryDirectory() as tmp:
            java = Path(tmp).resolve()
            library = compile_host(abi, java)
            generated = {p.name: p.read_bytes() for p in java.iterdir()}
        proguard = (
            generated.pop("proguard-wry.pro")
            + (
                f"\n-keep class {PACKAGE}.TauriActivity {{\n"
                "  public app.tauri.plugin.PluginManager getPluginManager();\n}\n"
                # found by their names: by the native library, and from Python
                "-keep class pytauri.** { *; }\n"
                "-keep class * extends pytauri.Plugin { *; }\n"
            ).encode()
        )
        # the same for every architecture
        kotlin = kotlin or libraries(generated, version)
        host = {"libpytauri_host.so": library, "proguard.pro": proguard, **kotlin}
        files = python | {f"{PREFIX}/{name}": data for name, data in host.items()}
        wheel = write_wheel(abi, files, version)
        print(f"{wheel} ({wheel.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
