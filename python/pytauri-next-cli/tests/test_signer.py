import base64
import json
import tarfile
from pathlib import Path

import pytest
from pytauri_next_cli import bundle, signer


def test_scrypt_params_match_libsodium() -> None:
    # minisign's defaults (keys made by other minisign tools): N=2^20, r=8, p=1
    assert signer._scrypt_params(33554432, 1073741824) == (1 << 20, 8, 1)  # pyright: ignore[reportPrivateUsage]
    # what `generate` writes: N=2^14, r=8, p=2 (16 MiB)
    assert signer._scrypt_params(1048576, 16777216) == (1 << 14, 8, 2)  # pyright: ignore[reportPrivateUsage]


def test_generate_sign_verify(tmp_path: Path) -> None:
    secret, public = signer.generate("pw")
    assert (
        base64.b64decode(public)
        .decode()
        .startswith("untrusted comment: minisign public key: ")
    )
    key = signer.SecretKey.load(secret, "pw")
    payload = tmp_path / "app.tar.gz"
    payload.write_bytes(b"payload" * 1000)
    signature = signer.sign_file(payload, key)
    assert (tmp_path / "app.tar.gz.sig").read_text() == signature
    assert signer.verify(payload, signature, public)

    payload.write_bytes(b"tampered")
    assert not signer.verify(payload, signature, public)
    _, other_public = signer.generate("")
    payload.write_bytes(b"payload" * 1000)
    assert not signer.verify(payload, signature, other_public)

    with pytest.raises(signer.SignerError, match="wrong password"):
        signer.SecretKey.load(secret, "nope")
    with pytest.raises(signer.SignerError, match="invalid"):
        signer.SecretKey.load(base64.b64encode(b"garbage\nAAAA\n").decode(), "")

    key_file = tmp_path / "my.key"
    key_file.write_text(secret)
    assert signer.SecretKey.load(str(key_file), "pw") == key


def test_updater_artifacts(tmp_path: Path) -> None:
    secret, public = signer.generate("")
    app = tmp_path / "My App.app"
    (app / "Contents" / "MacOS").mkdir(parents=True)
    (app / "Contents" / "MacOS" / "My App").write_text("exe")
    payload, sig, latest = bundle.updater_artifacts(
        [app],
        tauri_config={"version": "1.2.3"},
        out_dir=tmp_path,
        key=signer.SecretKey.load(secret, ""),
        base_url="https://example.com/releases/",
        notes="fixes",
    )
    assert payload.name == "My App.app.tar.gz"
    with tarfile.open(payload) as tar:  # the updater skips the first path component
        assert "My App.app/Contents/MacOS/My App" in tar.getnames()
    manifest = json.loads(latest.read_text())
    assert manifest["version"] == "1.2.3"
    assert manifest["notes"] == "fixes"
    entry = manifest["platforms"][bundle.updater_target()]
    assert entry["url"] == "https://example.com/releases/My%20App.app.tar.gz"
    assert entry["signature"] == sig.read_text()
    assert signer.verify(payload, entry["signature"], public)

    with pytest.raises(bundle.BundleError, match="no updater payload"):
        bundle.updater_artifacts(
            [tmp_path / "x.rpm"],
            tauri_config={},
            out_dir=tmp_path,
            key=None,
            base_url=None,
        )


def test_updater_artifacts_linux(tmp_path: Path) -> None:
    secret, public = signer.generate("")
    appimage = tmp_path / "my-app_1.0.0_x86_64.AppImage"
    deb = tmp_path / "my-app_1.0.0_amd64.deb"
    appimage.write_bytes(b"appimage")
    deb.write_bytes(b"deb")
    *_, latest = bundle.updater_artifacts(
        [deb, appimage],
        tauri_config={"version": "1.0.0"},
        out_dir=tmp_path,
        key=signer.SecretKey.load(secret, ""),
        base_url=None,
    )
    platforms = json.loads(latest.read_text())["platforms"]
    target = bundle.updater_target()
    assert platforms[target]["url"] == appimage.name
    assert platforms[f"{target}-deb"]["url"] == deb.name
    assert signer.verify(deb, platforms[f"{target}-deb"]["signature"], public)
