"""Android: generate the Gradle project, stage the Python root, build a signed APK/AAB.

The Python root is a cross-compiled CPython prepared beforehand (`--python-root`: a dir with
`lib/python3.14/` and `lib/libpython3.14.so`). It is packed as `assets/python.zip` (one stored
zip: aapt drops `_*` directories from loose assets) and `libpython` goes to `jniLibs`.

Signing reads the env vars `PYTAURI_ANDROID_KEYSTORE`, `PYTAURI_ANDROID_KEYSTORE_PASSWORD`,
`PYTAURI_ANDROID_KEY_ALIAS` and `PYTAURI_ANDROID_KEY_PASSWORD`, written to `gen/android/keystore.properties`.
Without them the release build stays unsigned.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import zipfile
from pathlib import Path

ABI = "arm64-v8a"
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


class AndroidError(Exception):
    """A step of the Android pipeline failed; the message says which."""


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


def write_keystore_properties(gen_dir: Path, env: dict[str, str] | None = None) -> bool:
    """Write `keystore.properties` from the env vars. Returns False (and writes nothing) if unset."""
    env = os.environ if env is None else env
    values = {key: env.get(var) for key, var in _ENV.items()}
    if not all(values.values()):
        return False
    lines = [f"{key}={value}" for key, value in values.items() if value]
    (gen_dir / "keystore.properties").write_text("\n".join(lines) + "\n", "utf-8")
    return True


def stage_python_root(python_root: Path, gen_dir: Path) -> tuple[Path, Path]:
    """Pack the Python root into `assets/python.zip` and copy `libpython` into `jniLibs`.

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
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_STORED) as z:
        for path in sorted(python_root.rglob("*")):
            rel = path.relative_to(python_root)
            if (
                not path.is_file()
                or "__pycache__" in rel.parts
                or path.name.startswith("libpython")
            ):
                continue
            z.write(path, rel.as_posix())

    jni = gen_dir / "app" / "src" / "main" / "jniLibs" / ABI
    jni.mkdir(parents=True, exist_ok=True)
    shutil.copy2(libpython, jni / libpython.name)
    return zip_path, jni / libpython.name


def run_tauri(
    tauri_dir: Path, args: list[str], *, env: dict[str, str] | None = None
) -> None:
    """Run `cargo tauri android <args>` in the project's `src-tauri`."""
    if shutil.which("cargo") is None:
        raise AndroidError("cargo not found")
    cmd = ["cargo", "tauri", "android", *args]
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
