"""`android`: the release signing patch, keystore file, and Python root staging."""

import importlib.util
import io
import json
import subprocess
import sys
import tarfile
import threading
import zipfile
from pathlib import Path
from typing import ClassVar, cast

import pytest
from pytauri_next_cli import _android_dev, _android_python, android

if sys.version_info >= (3, 11):
    import tomllib
else:
    import tomli as tomllib

GRADLE = """import java.util.Properties

android {
    buildTypes {
        getByName("debug") {
            isDebuggable = true
        }
        getByName("release") {
            optimization {
               enable = true
            }
        }
    }
}
"""


def test_patch_gradle_adds_release_signing_once(tmp_path: Path) -> None:
    gradle = tmp_path / "build.gradle.kts"
    gradle.write_text(GRADLE, "utf-8")

    assert android.patch_gradle(gradle) is True
    once = gradle.read_text("utf-8")
    assert 'signingConfig = signingConfigs.getByName("release")' in once
    assert once.index("signingConfigs {") < once.index("buildTypes {")

    assert android.patch_gradle(gradle) is False  # idempotent
    assert gradle.read_text("utf-8") == once


def test_patch_gradle_rejects_unknown_layout(tmp_path: Path) -> None:
    gradle = tmp_path / "build.gradle.kts"
    gradle.write_text("android {}\n", "utf-8")
    with pytest.raises(android.AndroidError, match="buildTypes"):
        android.patch_gradle(gradle)


def test_keystore_properties_only_when_all_set(tmp_path: Path) -> None:
    env = {
        "PYTAURI_ANDROID_KEYSTORE": "/k/up.jks",
        "PYTAURI_ANDROID_KEYSTORE_PASSWORD": "p1",
        "PYTAURI_ANDROID_KEY_ALIAS": "upload",
        "PYTAURI_ANDROID_KEY_PASSWORD": "p2",
    }
    assert android.write_keystore_properties(tmp_path, env) is True
    text = (tmp_path / "keystore.properties").read_text("utf-8")
    assert "storeFile=/k/up.jks" in text
    assert "keyAlias=upload" in text

    partial = tmp_path / "partial"
    partial.mkdir()
    assert (
        android.write_keystore_properties(partial, {"PYTAURI_ANDROID_KEY_ALIAS": "x"})
        is False
    )
    assert not (partial / "keystore.properties").exists()


def test_stage_python_root_packs_one_zip(tmp_path: Path) -> None:
    root = tmp_path / "pyroot"
    (root / "lib" / "python3.14" / "_path").mkdir(parents=True)
    (root / "lib" / "python3.14" / "_path" / "__init__.py").write_text("x", "utf-8")
    (root / "lib" / "python3.14" / "__pycache__").mkdir()
    (root / "lib" / "python3.14" / "__pycache__" / "a.pyc").write_bytes(b"x")
    (root / "lib" / "libpython3.14.so").write_bytes(b"so")
    gen = tmp_path / "gen" / "android"

    zip_path, libpython = android.stage_python_root(root, gen)

    with zipfile.ZipFile(zip_path) as z:
        names = z.namelist()
        assert (
            "lib/python3.14/_path/__init__.py" in names
        )  # `_*` dirs kept inside the zip
        assert not any(
            "__pycache__" in n or n.startswith("lib/libpython") for n in names
        )
        assert all(info.compress_type == zipfile.ZIP_DEFLATED for info in z.infolist())
    assert libpython.read_bytes() == b"so"


def test_stage_python_root_rejects_wrong_dir(tmp_path: Path) -> None:
    with pytest.raises(android.AndroidError, match="not a Python root"):
        android.stage_python_root(tmp_path, tmp_path / "gen")


def test_stage_python_root_moves_native_libs_to_jnilibs(tmp_path: Path) -> None:
    root = tmp_path / "pyroot"
    (root / "lib" / "python3.14").mkdir(parents=True)
    (root / "lib" / "libpython3.14.so").write_bytes(b"py")
    (root / "lib" / "libssl_python.so").write_bytes(b"ssl")
    gen = tmp_path / "gen"

    zip_path, _ = android.stage_python_root(root, gen)

    jni = gen / "app" / "src" / "main" / "jniLibs" / android.ABI
    assert (jni / "libssl_python.so").read_bytes() == b"ssl"
    with zipfile.ZipFile(zip_path) as z:
        assert not any(n.endswith(".so") for n in z.namelist())


def test_ignore_build_outputs_once(tmp_path: Path) -> None:
    (tmp_path / ".gitignore").write_text("node_modules\n", "utf-8")
    assert android.ignore_build_outputs(tmp_path) is True
    text = (tmp_path / ".gitignore").read_text("utf-8")
    assert text.startswith("node_modules\n")
    assert "src-android/gen/android/app/src/main/jniLibs/" in text
    assert android.ignore_build_outputs(tmp_path) is False
    assert (tmp_path / ".gitignore").read_text("utf-8") == text


def test_find_pytauri_src_from_a_checkout(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("PYTAURI_NEXT_SRC", raising=False)
    (tmp_path / "python" / "pytauri-wheel").mkdir(parents=True)
    (tmp_path / "python" / "pytauri-wheel" / "Cargo.toml").write_text("", "utf-8")
    app = tmp_path / "examples" / "app"
    app.mkdir(parents=True)
    assert android.find_pytauri_src(app) == tmp_path.resolve()


def test_dev_files_and_changes_name_the_same_paths(tmp_path: Path) -> None:
    package = tmp_path / "src" / "my_app"
    (package / "api").mkdir(parents=True)
    (package / "frontend").mkdir()
    (package / "__pycache__").mkdir()
    (package / "app.toml").write_text("", "utf-8")
    (package / "api" / "a.py").write_text("x = 1", "utf-8")
    (package / "frontend" / "index.html").write_text("", "utf-8")
    (package / "__pycache__" / "a.pyc").write_bytes(b"")

    files = android.dev_files(package, {"PYTAURI_NEXT_APP": "my_app:main"})
    assert {n for n in files if n.startswith("my_app/")} == {
        "my_app/app.toml",
        "my_app/api/a.py",
    }
    assert {"main.py", "env.json", "changes", "pytauri_next_cli/_runner.py"} <= set(
        files
    )

    class Recorder:
        sent: ClassVar[list[tuple[str, bytes]]] = []

        def run_as(self, script: str, data: bytes) -> None:
            self.sent.append((script, data))

    gone = package / "gone.py"
    android.push_changes(
        cast("android.Device", Recorder()), package, [package / "api" / "a.py", gone]
    )
    (_, archive), (_, line) = Recorder.sent
    with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
        assert tar.getnames() == ["my_app/api/a.py"]
    assert json.loads(line) == ["my_app/api/a.py"]


def test_changes_waits_for_whole_lines_and_drops_the_pyc(tmp_path: Path) -> None:
    source = tmp_path / "a.py"
    cached = Path(importlib.util.cache_from_source(str(source)))
    cached.parent.mkdir()
    cached.write_bytes(b"stale")
    changes = tmp_path / "changes"
    changes.write_text('["a.', "utf-8")
    lines = iter(_android_dev.Changes(changes, interval=0.01))

    def finish() -> None:
        with changes.open("a", encoding="utf-8") as f:
            f.write('py"]\n')

    threading.Timer(0.05, finish).start()
    assert json.loads(next(lines)) == [str(source)]
    assert not cached.exists()


def test_fingerprint_ignores_the_python_of_the_app(tmp_path: Path) -> None:
    app = tmp_path / "app"
    (app / "camera" / "android").mkdir(parents=True)

    def fingerprint() -> str:
        return android.build_fingerprint(tmp_path, app, [], None)

    (tmp_path / "pyproject.toml").write_text("a", "utf-8")
    before = fingerprint()
    (app / "app.py").write_text("x", "utf-8")
    assert fingerprint() == before
    (app / "camera" / "android" / "Camera.kt").write_text("x", "utf-8")
    kotlin = fingerprint()
    assert kotlin != before
    (tmp_path / "pyproject.toml").write_text("b", "utf-8")
    assert fingerprint() != kotlin


def _app(root: Path, plugins: str = "") -> Path:
    app = root / "src-python" / "my_app"
    app.mkdir(parents=True)
    (root / "pyproject.toml").write_text(
        '[project]\nname = "my-app"\n[tool.pytauri-next]\napp = "my_app:main"\n',
        "utf-8",
    )
    (app / "app.toml").write_text(
        'productName = "My app"\nversion = "1.2.3"\nidentifier = "com.example.my-app"\n'
        f'[[app.windows]]\nbackgroundColor = "#102030"\n{plugins}',
        "utf-8",
    )
    gen = root / "src-android" / "gen" / "android"
    (gen / "app" / "src" / "main").mkdir(parents=True)
    (gen / "build.gradle.kts").write_text("buildscript {}\n", "utf-8")
    (gen / "app" / "build.gradle.kts").write_text(
        GRADLE.replace(
            "android {\n",
            'android {\n    compileSdk = 37\n    applicationId = "com.example.my_app"\n',
        ),
        "utf-8",
    )
    (gen / "app" / "src" / "main" / "AndroidManifest.xml").write_text(
        '<manifest>\n    <uses-permission android:name="android.permission.INTERNET" />\n'
        "\n    <application />\n</manifest>\n",
        "utf-8",
    )
    return app


def test_the_host_follows_the_app(tmp_path: Path) -> None:
    app = _app(tmp_path, "[plugins.dialog]\n[plugins.updater]\n")
    host = android.sync_host(tmp_path, app, "my_app:main")
    cargo = tomllib.loads((host / "Cargo.toml").read_text("utf-8"))
    assert cargo["package"]["version"] == "1.2.3"
    # only what `app.toml` enables, and exists on Android
    assert cargo["dependencies"]["pytauri-wheel"]["features"] == ["plugin-dialog"]
    assert "tauri-plugin-dialog" in cargo["dependencies"]
    assert "tauri-plugin-updater" not in cargo["dependencies"]
    assert not [
        p for p in host.rglob("*") if p.is_file() and "{{" in p.read_text("utf-8")
    ]

    # nothing changed: nothing is written, or cargo and Gradle would build again
    before = {p: p.stat().st_mtime_ns for p in host.rglob("*") if p.is_file()}
    android.sync_host(tmp_path, app, "my_app:main")
    assert {p: p.stat().st_mtime_ns for p in host.rglob("*") if p.is_file()} == before


def test_the_activity_of_the_user_is_kept(tmp_path: Path) -> None:
    app = _app(tmp_path)
    host = android.sync_host(tmp_path, app, "my_app:main")
    (path,) = host.rglob("MainActivity.kt")
    assert '"#102030"' in path.read_text("utf-8")
    mine = path.read_text("utf-8").split("\n", 1)[1] + "// mine\n"
    path.write_text(mine, "utf-8")
    android.sync_host(tmp_path, app, "my_app:main")
    assert path.read_text("utf-8") == mine


def _kotlin(site: Path, name: str, extra: str = "") -> None:
    directory = site / name / "android"
    directory.mkdir(parents=True)
    (directory / "plugin.toml").write_text(
        f'name = "{name}"\nclass = "com.example.{name}.P"\n{extra}', "utf-8"
    )
    (directory / "P.kt").write_text("class P", "utf-8")


def test_kotlin_plugins_come_and_go(tmp_path: Path) -> None:
    app = _app(tmp_path)
    site = tmp_path / "site"
    _kotlin(
        site,
        "camera",
        'permissions = ["android.permission.CAMERA"]\ndependencies = ["a.b:c:1.0"]\n',
    )
    native = android.find_native(site)
    host = android.sync_host(tmp_path, app, "my_app:main", native=native)
    module = host / "gen" / "android" / "app"
    manifest = module / "src" / "main" / "AndroidManifest.xml"
    original = manifest.read_text("utf-8")
    assert original.count("android.permission.CAMERA") == 1
    assert '("camera", "com.example.camera", "P")' in (
        host / "native-plugins.rs"
    ).read_text("utf-8")
    assert 'implementation("a.b:c:1.0")' in (
        module / "pytauri.build.gradle.kts"
    ).read_text("utf-8")
    assert list(module.rglob("camera/P.kt"))

    android.sync_host(tmp_path, app, "my_app:main", native=native)
    assert manifest.read_text("utf-8") == original  # once

    android.sync_host(tmp_path, app, "my_app:main", native=[])
    assert "CAMERA" not in manifest.read_text("utf-8")
    assert "INTERNET" in manifest.read_text("utf-8")
    assert not list(module.rglob("P.kt"))


@pytest.mark.parametrize(
    "extra",
    [
        'permissions = ["x\\" /><evil"]\n',
        'dependencies = ["a:b:1\\")\\nexec("]\n',
        "unknown = 1\n",
    ],
)
def test_a_plugin_cannot_inject_code_in_the_build(tmp_path: Path, extra: str) -> None:
    _kotlin(tmp_path, "bad", extra)
    with pytest.raises(android.AndroidError, match=r"plugin\.toml"):
        android.find_native(tmp_path)


def test_the_root_of_an_architecture_is_a_library_of_it(tmp_path: Path) -> None:
    root = tmp_path / "root"
    (root / "lib" / "python3.14" / "_x").mkdir(parents=True)
    (root / "lib" / "python3.14" / "_x" / "native.so").write_bytes(b"ext")
    (root / "lib" / "libpython3.14.so").write_bytes(b"py")
    jni = tmp_path / "jni"
    (jni / "arm64-v8a").mkdir(parents=True)
    (jni / "arm64-v8a" / "libold.so").write_bytes(b"")
    abi = android.ABIS["aarch64"]
    _android_python.stage(root, abi, jni)
    assert {p.name for p in (jni / "arm64-v8a").iterdir()} == {
        "libpython3.14.so",
        "libpyroot.so",
    }
    first = (jni / "arm64-v8a" / "libpyroot.so").read_bytes()
    with zipfile.ZipFile(io.BytesIO(first)) as z:
        assert z.namelist() == ["lib/python3.14/_x/native.so"]
    _android_python.stage(root, abi, jni)
    assert (jni / "arm64-v8a" / "libpyroot.so").read_bytes() == first  # reproducible


def test_prune_keeps_what_packages_import(tmp_path: Path) -> None:
    for name in (
        "a/__init__.py",
        "a/bin/tool.py",
        "a/tests/test_a.py",
        "a/a.pyi",
        "a/data.txt",
        "a/big/x.py",
        "bin/script",
        "a-1.0.dist-info/METADATA",
    ):
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("", "utf-8")
    _android_python.prune(tmp_path, ["a/big"])
    left = {
        p.relative_to(tmp_path).as_posix() for p in tmp_path.rglob("*") if p.is_file()
    }
    assert left == {
        "a/__init__.py",
        "a/bin/tool.py",
        "a/data.txt",
        "a-1.0.dist-info/METADATA",
    }


def test_settings_reject_a_typo(tmp_path: Path) -> None:
    pyproject = tmp_path / "pyproject.toml"
    pyproject.write_text('[tool.pytauri-next.android]\nindex-url = "x"\n', "utf-8")
    with pytest.raises(android.AndroidError, match="index-url"):
        _android_python.settings(tmp_path)


def test_a_built_wheel_is_found_with_an_empty_cache(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The first build on a computer: the cache does not exist before the first wheel."""
    cache = tmp_path / "cache"
    calls: list[list[str]] = []

    def run(cmd: list[str], **_: object) -> subprocess.CompletedProcess[str]:
        calls.append(cmd)
        return subprocess.CompletedProcess(cmd, 0, "", "")

    monkeypatch.setattr(_android_python, "CACHE", cache)
    monkeypatch.setattr(_android_python, "host_python", lambda: "python")
    monkeypatch.setattr(_android_python, "_uv", lambda: "uv")
    monkeypatch.setattr(_android_python.subprocess, "run", run)
    abi = next(iter(_android_python.ABIS.values()))
    _android_python.install(
        ["x"], tmp_path / "site", abi, env={}, wheels=[], index_urls=[]
    )
    assert str(cache / "wheels") in calls[0]


def test_keystore_properties_escape_what_java_reads(tmp_path: Path) -> None:
    env = {
        "PYTAURI_ANDROID_KEYSTORE": r"D:\a\_temp\app.keystore",
        "PYTAURI_ANDROID_KEYSTORE_PASSWORD": " é\\n",
        "PYTAURI_ANDROID_KEY_ALIAS": "app",
        "PYTAURI_ANDROID_KEY_PASSWORD": "p=#!:",
    }
    assert android.write_keystore_properties(tmp_path, env)
    text = (tmp_path / "keystore.properties").read_text("utf-8")
    assert r"storeFile=D:\\a\\_temp\\app.keystore" in text
    assert r"password=\ \u00e9\\n" in text
    assert "=p=#!:" in text  # only special before the first `=`
