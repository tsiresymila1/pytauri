"""`android`: the release signing patch, keystore file, and Python root staging."""

import zipfile
from pathlib import Path

import pytest
from pytauri_next_cli import android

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


def test_stage_python_root_packs_one_stored_zip(tmp_path: Path) -> None:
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
        assert all(info.compress_type == zipfile.ZIP_STORED for info in z.infolist())
    assert libpython.read_bytes() == b"so"


def test_stage_python_root_rejects_wrong_dir(tmp_path: Path) -> None:
    with pytest.raises(android.AndroidError, match="not a Python root"):
        android.stage_python_root(tmp_path, tmp_path / "gen")
