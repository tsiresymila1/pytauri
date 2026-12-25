"""What the Android and iOS wheels of `pytauri-next-wheel` share: see `build_host.py`."""

import base64
import hashlib
import subprocess
import tarfile
import tempfile
import zipfile
from pathlib import Path

import tomllib

ROOT = Path(__file__).resolve().parents[1]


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
    out: Path, platform: str, files: dict[str, bytes], version: str
) -> Path:
    """Write the wheel of `platform` into `out`."""
    tag = f"cp314-cp314-{platform}"
    info = f"pytauri_next_wheel-{version}.dist-info"
    files = {
        **files,
        f"{info}/WHEEL": (
            "Wheel-Version: 1.0\nGenerator: phone_wheel.py\n"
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
    out.mkdir(parents=True, exist_ok=True)
    wheel = out / f"pytauri_next_wheel-{version}-{tag}.whl"
    with zipfile.ZipFile(wheel, "w", zipfile.ZIP_DEFLATED) as z:
        for name, data in files.items():
            z.writestr(name, data)
    return wheel
