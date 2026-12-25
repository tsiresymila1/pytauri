"""The Python side of an iOS app: CPython, the packages, and the frameworks iOS wants.

Packages are resolved by uv for iOS (`sys_platform == "ios"`), as wheels: from PyPI, the
`index-urls` of `[tool.pytauri-next.ios]`, and a local cache. iOS only loads native code
that is in a signed framework: each native module becomes one (`frameworks`).
"""

from __future__ import annotations

import hashlib
import os
import plistlib
import shutil
import subprocess
import sys
import tarfile
import tempfile
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

if sys.version_info >= (3, 11):
    import tomllib
else:
    import tomli as tomllib  # pyright: ignore[reportMissingImports]

from pytauri_next_cli import _android_python as phone
from pytauri_next_cli._android_python import CIBUILDWHEEL, PYTHON, AndroidError

SUPPORT = "3.14-b16"
"""CPython 3.14 for iOS, built by https://github.com/beeware/Python-Apple-support."""
SUPPORT_SHA256 = "6325ff19b7ec06d0d90b882903d24000ff6935f1e8936674a100c6115cca26f2"
CACHE = Path(
    os.environ.get("PYTAURI_IOS_CACHE", Path.home() / ".cache" / "pytauri-ios")
)
"""Downloads, and wheels built from source."""
MIN_VERSION = "15.0"


class IosError(AndroidError):
    """A step of the iOS pipeline failed; the message says which."""


@dataclass(frozen=True)
class Slice:
    """The iPhones, or the simulators of a Mac with an Apple processor."""

    name: str
    """Xcode's `PLATFORM_NAME`."""
    target: str
    """Rust's name."""
    triple: str
    """uv's name."""
    directory: str
    """In `Python.xcframework`."""

    system = "iOS"
    side = "ios"
    needs = "0.9.20"

    @property
    def tag(self) -> str:
        """The platform tag of its wheels."""
        return f"ios_13_0_arm64_{self.name}"

    @property
    def simulator(self) -> bool:
        """Whether it is not a real device."""
        return self.name == "iphonesimulator"

    @property
    def env(self) -> dict[str, str]:
        """For uv: the oldest version of iOS the app runs on."""
        return {"IPHONEOS_DEPLOYMENT_TARGET": MIN_VERSION}

    @property
    def cache(self) -> Path:
        """Of the downloads, and of the wheels built here."""
        return CACHE

    def build(self, name: str, version: str, env: dict[str, str]) -> Path:
        """See `build_wheel`."""
        return build_wheel(name, version, self, env)

    def loads(self, name: str) -> bool:
        """Whether an app can load this file of a package added after it was built.

        An iPhone only loads the native code signed with the app.
        """
        return self.simulator or not name.endswith((".so", ".dylib"))


SLICES = {
    "device": Slice("iphoneos", "aarch64-apple-ios", "arm64-apple-ios", "ios-arm64"),
    "simulator": Slice(
        "iphonesimulator",
        "aarch64-apple-ios-sim",
        "arm64-apple-ios-simulator",
        "ios-arm64_x86_64-simulator",
    ),
}


ORIENTATIONS = {
    "auto": ["Portrait", "LandscapeLeft", "LandscapeRight"],
    "portrait": ["Portrait"],
    "landscape": ["LandscapeLeft", "LandscapeRight"],
}


@dataclass(frozen=True)
class Settings:
    """`[tool.pytauri-next.ios]` in `pyproject.toml`."""

    index_urls: list[str] = field(default_factory=list)
    """More package indexes with iOS wheels, e.g. `https://pypi.flet.dev`."""
    exclude: list[str] = field(default_factory=list)
    """Files left out of the app: patterns relative to `site-packages`."""
    sources: bool = False
    """Release builds: keep the `.py` files, not only their bytecode."""
    fullscreen: bool = False
    """Hide the status bar, and keep the screen on (games, videos)."""
    orientation: str = "auto"
    """One of `ORIENTATIONS`."""
    team: str | None = None
    """The Apple developer team that signs the app, 10 characters."""


def settings(root: Path) -> Settings:
    """Read `[tool.pytauri-next.ios]` of the project."""
    data: dict[str, Any] = tomllib.loads((root / "pyproject.toml").read_text("utf-8"))
    table = data.get("tool", {}).get("pytauri-next", {}).get("ios", {})
    known = {name.replace("_", "-") for name in Settings.__dataclass_fields__}
    unknown = sorted(set(table) - known)
    if unknown:
        raise IosError(f"[tool.pytauri-next.ios]: unknown settings {unknown}")
    orientation = table.get("orientation", "auto")
    if orientation not in ORIENTATIONS:
        raise IosError(
            f"[tool.pytauri-next.ios]: `orientation` is one of {', '.join(ORIENTATIONS)}, "
            f"not {orientation!r}"
        )
    return Settings(**{name.replace("-", "_"): value for name, value in table.items()})


def python_framework(version: str = SUPPORT) -> Path:
    """CPython for iOS, downloaded once into the cache: its `Python.xcframework`."""
    directory = CACHE / f"python-{version}"
    found = directory / "Python.xcframework"
    if (found / "Info.plist").is_file():
        return found
    CACHE.mkdir(parents=True, exist_ok=True)
    python, _, build = version.partition("-")
    url = (
        "https://github.com/beeware/Python-Apple-support/releases/download/"
        f"{version}/Python-{python}-iOS-support.{build}.tar.gz"
    )
    print(f"[ios] downloading {url}")
    with tempfile.TemporaryDirectory(dir=CACHE) as tmp:
        archive = Path(tmp) / "python.tar.gz"
        urllib.request.urlretrieve(url, archive)
        if hashlib.sha256(archive.read_bytes()).hexdigest() != SUPPORT_SHA256:
            raise IosError(f"{url}: wrong checksum")
        with tarfile.open(archive) as tar:
            members = [m for m in tar if m.name.lstrip("./").startswith(found.name)]
            tar.extractall(Path(tmp) / "out", members=members, filter="data")
        shutil.rmtree(directory, ignore_errors=True)
        (Path(tmp) / "out").rename(directory)
    if not (found / "Info.plist").is_file():
        raise IosError(f"unexpected layout in {url}")
    return found


_NO_WHEEL = """\
{name} is not on PyPI for iOS ({slice}). Take it from an index that has it, in pyproject.toml:

    [tool.pytauri-next.ios]
    index-urls = ["https://pypi.flet.dev"]

It could not be built here either (see above)"""


def build_wheel(
    name: str, version: str, target: Slice, env: dict[str, str], out: Path | None = None
) -> Path:
    """Build a package from its source, for iOS; returns the wheel, in the cache."""
    out = out or CACHE / "wheels"
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="pytauri-ios-") as tmp:
        src = phone.download_sdist(name, version, Path(tmp))
        built = Path(tmp) / "out"
        # pure Python: the wheel of this computer is the one of iOS
        print(f"[ios] building {name} {version}")
        pure = [phone.uv(), "build", "--wheel", "-q", "--python", phone.host_python()]
        subprocess.run([*pure, "-o", str(built), str(src)], check=False)
        if not list(built.glob("*-none-any.whl")):
            shutil.rmtree(built, ignore_errors=True)
            arch = f"arm64_{target.name}"
            print(f"[ios] compiling {name} {version} for {target.name}")
            subprocess.run(
                [
                    *(phone.uv(), "tool", "run", CIBUILDWHEEL, "--platform", "ios"),
                    *("--archs", arch, "--output-dir", str(built), str(src)),
                ],
                env={**env, "CIBW_BUILD": f"cp314-ios_{arch}", "CIBW_TEST_SKIP": "*"},
                check=False,
            )
        wheel = next(built.glob("*.whl"), None)
        if wheel is None:
            raise IosError(_NO_WHEEL.format(name=name, slice=target.name))
        return Path(shutil.copy2(wheel, out / wheel.name))


RUNTIME = "runtime"
"""In the directory of a slice: what the iOS wheel of `pytauri-next-wheel` brings."""


def _move_runtime(site: Path, out: Path) -> None:
    """The native side of the app, its header and its Swift files."""
    source = site / "pytauri_wheel" / "_ios"
    if not (source / "swift").is_dir():
        raise IosError(
            f"the app needs pytauri-next-wheel {Slice.needs} or later: change it in "
            "`dependencies` of pyproject.toml, then run `uv sync`"
        )
    shutil.rmtree(out / RUNTIME, ignore_errors=True)
    shutil.move(source, out / RUNTIME)


def _framework(
    binary: Path, name: str, directory: Path, bundle: str, target: Slice
) -> Path:
    """Make a framework of a dynamic library."""
    framework = directory / f"{name}.framework"
    framework.mkdir(parents=True)
    shutil.move(binary, framework / name)
    identifier = "".join(c if c.isalnum() or c in ".-" else "-" for c in name)
    platform = "iPhoneSimulator" if target.simulator else "iPhoneOS"
    info = {
        "CFBundleDevelopmentRegion": "en",
        "CFBundleExecutable": name,
        "CFBundleIdentifier": f"{bundle}.{identifier}",
        "CFBundleInfoDictionaryVersion": "6.0",
        "CFBundleName": name[:15],
        "CFBundlePackageType": "FMWK",
        "CFBundleShortVersionString": "1.0",
        "CFBundleSupportedPlatforms": [platform],
        "CFBundleVersion": "1",
        "MinimumOSVersion": MIN_VERSION,
    }
    (framework / "Info.plist").write_bytes(plistlib.dumps(info))
    return framework


def frameworks(root: Path, out: Path, bundle: str, target: Slice) -> None:
    """Move the native modules of `root` (the directory `python` of the app) to frameworks.

    A `.fwork` file stays in place of each, that `importlib` follows; and `.origin`, next to
    the library, is the way back.
    """
    lib = root / "lib" / f"python{PYTHON}"
    for so in sorted(lib.rglob("*.so")):
        base = next(
            (
                d
                for d in (lib / "site-packages", lib / "lib-dynload")
                if d in so.parents
            ),
            lib,
        )
        name = ".".join((*so.relative_to(base).parts[:-1], so.name.split(".")[0]))
        link = so.with_suffix(".fwork")
        framework = _framework(so, name, out, bundle, target)
        link.write_text(f"Frameworks/{name}.framework/{name}\n", "utf-8")
        origin = Path(root.name) / link.relative_to(root)
        (framework / f"{name}.origin").write_text(f"{origin.as_posix()}\n", "utf-8")


def build_root(
    requirements: list[str],
    out: Path,
    target: Slice,
    *,
    bundle: str,
    env: dict[str, str],
    config: Settings,
    release: bool,
    wheels: list[Path],
    pytauri_src: Path | None = None,
) -> Path:
    """What the app has besides its own code: `out/python`, and `out/Frameworks`."""
    if out.exists():
        shutil.rmtree(out)
    python = python_framework()
    root = out / "python"
    phone.copy_stdlib(python, root)
    lib = root / "lib" / f"python{PYTHON}"
    # the files of this processor: `lib-dynload`, the configuration of the build
    native = python / target.directory / "lib-arm64" / f"python{PYTHON}"
    shutil.copytree(
        native,
        lib,
        dirs_exist_ok=True,
        ignore=lambda _, names: {n for n in names if n.startswith(phone.DYNLOAD_SKIP)},
    )
    site = lib / "site-packages"
    ours = [] if pytauri_src is None else [str(phone.src_wheel(pytauri_src, target))]
    phone.install(
        # OpenSSL cannot read the certificates of iOS
        [*requirements, *ours, "certifi"],
        site,
        target,
        env=env,
        wheels=wheels,
        index_urls=config.index_urls,
    )
    if pytauri_src is not None:
        phone.copy_pytauri(pytauri_src, site)
    _move_runtime(site, out)
    phone.prune(site, config.exclude)
    if release:
        for so in sorted(root.rglob("*.so")):
            subprocess.run(
                ["xcrun", "strip", "-x", str(so)], check=True, stderr=subprocess.DEVNULL
            )
    phone.compile_bytecode(lib, sources=config.sources or not release)

    libraries = out / "Frameworks"
    frameworks(root, libraries, bundle, target)
    host = _framework(
        out / RUNTIME / "PytauriHost", "PytauriHost", libraries, bundle, target
    )
    (host / "Headers").mkdir()
    shutil.copy2(out / RUNTIME / "PytauriHost.h", host / "Headers")
    (host / "Modules").mkdir()
    (host / "Modules" / "module.modulemap").write_text(
        'framework module PytauriHost {\n  umbrella header "PytauriHost.h"\n  export *\n}\n',
        "utf-8",
    )
    source = python / target.directory / "Python.framework"
    thin = out / RUNTIME / "libpython"
    shutil.copy2(source / "Python", thin)
    if target.simulator:  # it has the two processors of the Macs
        lipo = ["xcrun", "lipo", str(thin), "-thin", "arm64", "-output", str(thin)]
        subprocess.run(lipo, check=True)
    _framework(thin, "Python", libraries, bundle, target)
    return out
