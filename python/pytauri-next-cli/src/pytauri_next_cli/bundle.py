"""`pytauri-next bundle`: a standalone app with an embedded Python, without Rust.

macOS layout (`<productName>.app`):

```text
Contents/
  Info.plist
  MacOS/<productName>      # the Python executable itself, so macOS ties it to the bundle
  lib/libpython3.X.dylib   # only if the executable (python-build-standalone) needs it
  lib/python3.X/site-packages/
    <the app wheel and its dependencies>
    sitecustomize.py       # starts the app when the executable runs without arguments
  Resources/icon.icns
```

The Python is a relocatable python-build-standalone build managed by `uv`.
"""

from __future__ import annotations

import io
import os
import platform
import plistlib
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import urllib.request
import zipfile
from collections.abc import Generator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from pytauri_next_cli import sidecar

__all__ = [
    "BundleError",
    "bundle_linux",
    "bundle_macos",
    "bundle_windows",
    "sitecustomize_source",
]

# not needed by a GUI app: keeps the bundle smaller
_STDLIB_IGNORE = shutil.ignore_patterns(
    "test",
    "tests",
    "idle_test",
    "idlelib",
    "turtledemo",
    "tkinter",
    "ensurepip",
    "lib2to3",
    "pydoc_data",
    "pip",
    "pip-*",
    "tcl*",
    "tk*",
    "itcl*",
    "libtcl*",
    "libtk*",
    "thread[0-9]*",
    "pkgconfig",
    "_tkinter*",
)


# kept on disk: `os.pyc` is the landmark Python finds its prefix with
_STDLIB_ON_DISK = {"site-packages", "lib-dynload", "os.pyc"}


def _zip_stdlib(stdlib: Path, archive: Path) -> None:
    """Move the standard library into `lib/pythonXY.zip`, already on `sys.path`."""
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for top in sorted(stdlib.iterdir()):
            if top.name in _STDLIB_ON_DISK or top.name.startswith("config-"):
                continue
            files = sorted(top.rglob("*")) if top.is_dir() else [top]
            for path in files:
                if path.is_file():
                    z.write(path, path.relative_to(stdlib).as_posix())
            if top.is_dir():
                shutil.rmtree(top)
            else:
                top.unlink()


def _compile_and_zip(python: Path, stdlib: Path, archive: Path) -> None:
    """Bytecode only, then the standard library zipped into `archive`.

    Each module is shipped once as a `.pyc` next to where its `.py` was (no source,
    no `__pycache__`): about half the size of the Python files. Tracebacks then show
    no source lines.
    """
    # ponytail: optimize level 0, `-OO` would strip docstrings some libraries read
    _run([str(python), "-I", "-m", "compileall", "-q", "-b", "-j0", str(stdlib)])
    for path in list(stdlib.rglob("*")):
        if path.name == "__pycache__" and path.is_dir():
            shutil.rmtree(path)
        elif path.suffix == ".py" and path.with_suffix(".pyc").is_file():
            path.unlink()
    _zip_stdlib(stdlib, archive)


def _install(python: Path, wheel: Path, site_packages: Path, entry: str) -> None:
    """Install the app wheel and its dependencies, and the autostart `sitecustomize`."""
    uv = shutil.which("uv")
    assert uv is not None  # checked by `find_python`
    _run(
        [
            uv,
            "pip",
            "install",
            "--quiet",
            "--python",
            str(python),
            "--break-system-packages",
            str(wheel),
        ],
        cwd=wheel.parent,
    )
    _prune(site_packages)
    (site_packages / "sitecustomize.py").write_text(
        sitecustomize_source(entry), "utf-8"
    )


# never imported by a running app: test suites, type stubs, C/Cython sources
_SITE_PACKAGES_DIRS = {"tests", "test", "__pycache__"}
_SITE_PACKAGES_FILES = {".pyi", ".pyx", ".pxd", ".pxi", ".c", ".cpp", ".h", ".hpp"}


def _prune(site_packages: Path) -> None:
    """Remove what installed packages ship but an app never loads."""
    # ponytail: fixed lists, add an `exclude` setting when an app needs its own
    for path in sorted(site_packages.rglob("*"), reverse=True):  # children first
        if path.is_dir() and path.name in _SITE_PACKAGES_DIRS:
            shutil.rmtree(path)
        elif path.is_file() and (
            path.suffix in _SITE_PACKAGES_FILES or path.name == "py.typed"
        ):
            path.unlink()


_LIBPYTHON = re.compile(rb"libpython3[\w.]*\.(?:so|dylib)")


def _drop_libpython(lib: Path, exe: Path) -> None:
    """Remove `libpython`, a second copy of Python, when nothing is linked to it.

    The executable of python-build-standalone has Python in it, or needs this library:
    it depends on the version and on the system.
    """
    ours = [p for p in lib.glob("libpython3*") if not p.is_dir()]
    users = [exe, *lib.rglob("*.so*"), *lib.rglob("*.dylib")]
    for path in users:
        if path not in ours and path.is_file() and _LIBPYTHON.search(path.read_bytes()):
            return
    for path in ours:
        path.unlink()


def _slim(contents: Path, exe: Path, pyver: str, signing: _MacSigning) -> None:
    """macOS: bytecode only, zipped standard library, stripped and re-signed binaries."""
    lib = contents / "lib"
    _compile_and_zip(exe, lib / pyver, lib / f"{pyver.replace('.', '')}.zip")
    _drop_libpython(lib, exe)
    machos = [exe, *lib.rglob("*.so"), *lib.rglob("*.dylib")]
    machos = [m for m in machos if m.is_file() and not m.is_symlink()]
    # stripping invalidates signatures: each binary is re-signed below
    _run(["strip", "-x", *map(str, machos)], quiet=True)
    signing.sign(machos)


# what an embedded Python needs under the hardened runtime: native extensions from
# PyPI (signed by others, or not at all) and ctypes/cffi callbacks
_ENTITLEMENTS = {
    "com.apple.security.cs.disable-library-validation": True,
    "com.apple.security.cs.allow-unsigned-executable-memory": True,
}


@dataclass
class _MacSigning:
    """`codesign` with an identity: ad hoc (`-`) by default, or a Developer ID.

    Like tauri-cli: `APPLE_SIGNING_IDENTITY` (or `bundle.macOS.signingIdentity`) names
    the identity; `APPLE_CERTIFICATE` (base64 `.p12`) and `APPLE_CERTIFICATE_PASSWORD`
    import it into a temporary keychain first (CI).
    """

    identity: str = "-"
    keychain: Path | None = None
    entitlements: Path | None = None

    @property
    def adhoc(self) -> bool:
        return self.identity == "-"

    def sign(self, paths: Sequence[Path], *, entitlements: bool = False) -> None:
        args = ["codesign", "--force", "--sign", self.identity]
        if not self.adhoc:
            args += ["--options", "runtime", "--timestamp"]
        if self.keychain is not None:
            args += ["--keychain", str(self.keychain)]
        if entitlements and self.entitlements is not None:
            args += ["--entitlements", str(self.entitlements)]
        _run([*args, *map(str, paths)], quiet=self.adhoc)


@contextmanager
def _mac_signing(
    bundle_cfg: dict[str, Any], app_dir: Path
) -> Generator[_MacSigning, None, None]:
    macos_cfg: dict[str, Any] = bundle_cfg.get("macOS", {})
    identity = (
        os.environ.get("APPLE_SIGNING_IDENTITY")
        or macos_cfg.get("signingIdentity")
        or "-"
    )
    with tempfile.TemporaryDirectory() as tmp:
        signing = _MacSigning(identity)
        custom = macos_cfg.get("entitlements")
        signing.entitlements = Path(tmp) / "entitlements.plist"
        if custom:
            shutil.copyfile(app_dir / custom, signing.entitlements)
        else:
            with signing.entitlements.open("wb") as f:
                plistlib.dump(_ENTITLEMENTS, f)
        certificate = os.environ.get("APPLE_CERTIFICATE")
        if certificate and not signing.adhoc:
            import base64  # noqa: PLC0415

            keychain = Path(tmp) / "signing.keychain-db"
            password = _token()
            p12 = Path(tmp) / "certificate.p12"
            p12.write_bytes(base64.b64decode(certificate))
            _run(
                ["security", "create-keychain", "-p", password, str(keychain)],
                quiet=True,
            )
            _run(["security", "set-keychain-settings", str(keychain)], quiet=True)
            _run(
                ["security", "unlock-keychain", "-p", password, str(keychain)],
                quiet=True,
            )
            _run(
                [
                    "security",
                    "import",
                    str(p12),
                    "-k",
                    str(keychain),
                    "-P",
                    os.environ.get("APPLE_CERTIFICATE_PASSWORD", ""),
                    "-T",
                    "/usr/bin/codesign",
                ],
                quiet=True,
            )
            _run(
                [
                    "security",
                    "set-key-partition-list",
                    "-S",
                    "apple-tool:,apple:,codesign:",
                    "-s",
                    "-k",
                    password,
                    str(keychain),
                ],
                quiet=True,
            )
            signing.keychain = keychain
        try:
            yield signing
        finally:
            if signing.keychain is not None:
                subprocess.run(
                    ["security", "delete-keychain", str(signing.keychain)],
                    capture_output=True,
                    check=False,
                )


def _token() -> str:
    import secrets  # noqa: PLC0415

    return secrets.token_urlsafe(24)


def _notarize(app: Path) -> bool:
    """Notarize and staple `app` when Apple credentials are set; returns whether it did.

    Like tauri-cli: `APPLE_API_KEY`, `APPLE_API_ISSUER` and `APPLE_API_KEY_PATH` (an App
    Store Connect API key), or `APPLE_ID`, `APPLE_PASSWORD` (app-specific password) and
    `APPLE_TEAM_ID`.
    """
    env = os.environ
    if (
        env.get("APPLE_API_KEY")
        and env.get("APPLE_API_ISSUER")
        and env.get("APPLE_API_KEY_PATH")
    ):
        credentials = [
            "--key",
            env["APPLE_API_KEY_PATH"],
            "--key-id",
            env["APPLE_API_KEY"],
            "--issuer",
            env["APPLE_API_ISSUER"],
        ]
    elif env.get("APPLE_ID") and env.get("APPLE_PASSWORD") and env.get("APPLE_TEAM_ID"):
        credentials = [
            "--apple-id",
            env["APPLE_ID"],
            "--password",
            env["APPLE_PASSWORD"],
            "--team-id",
            env["APPLE_TEAM_ID"],
        ]
    else:
        return False
    with tempfile.TemporaryDirectory() as tmp:
        archive = Path(tmp) / f"{app.stem}.zip"
        _run(["ditto", "-c", "-k", "--keepParent", str(app), str(archive)], quiet=True)
        print(
            f"notarizing {app.name} (this takes a few minutes)",
            file=sys.stderr,
            flush=True,
        )
        result = subprocess.run(
            ["xcrun", "notarytool", "submit", str(archive), "--wait", *credentials],
            capture_output=True,
            text=True,
            check=False,
        )
        if result.returncode != 0 or "status: Accepted" not in result.stdout:
            raise BundleError(f"notarization failed:\n{result.stdout}{result.stderr}")
    _run(["xcrun", "stapler", "staple", str(app)], quiet=True)
    return True


def _sidecars(tauri_config: dict[str, Any], tauri_dir: Path) -> list[tuple[Path, str]]:
    """The `bundle.externalBin` files of the app (see `sidecar`)."""
    try:
        return sidecar.external_bins(tauri_config, tauri_dir)
    except sidecar.SidecarError as e:
        raise BundleError(str(e)) from e


class BundleError(Exception):
    """A bundling error reported to the user."""


def _run(args: Sequence[str], *, cwd: Path | None = None, quiet: bool = False) -> None:
    code = subprocess.run(
        list(args), cwd=cwd, capture_output=quiet, check=False
    ).returncode
    if code != 0:
        raise BundleError(f"`{' '.join(args)}` failed with code {code}")


def _free_threaded(python: Path) -> bool:
    """Whether `python` is a free-threaded (no-GIL) build."""
    code = "import sysconfig; print(sysconfig.get_config_var('Py_GIL_DISABLED') or 0)"
    result = subprocess.run(
        [str(python), "-c", code], capture_output=True, text=True, check=False
    )
    return result.stdout.strip() == "1"


def find_python(version: str) -> Path:
    """The real executable of a uv-managed (python-build-standalone) Python."""
    uv = shutil.which("uv")
    if uv is None:
        raise BundleError(
            "uv is required to bundle Python (https://docs.astral.sh/uv/)"
        )
    # `--system` and no `VIRTUAL_ENV`: not the project's venv (run through `uv run`), whose
    # interpreter is a launcher on Windows and may be the OS Python on Linux
    find = [
        uv,
        "python",
        "find",
        "--no-project",
        "--system",
        "--managed-python",
        version,
    ]
    env = {k: v for k, v in os.environ.items() if k != "VIRTUAL_ENV"}

    def run_find() -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            find, capture_output=True, text=True, env=env, check=False
        )

    result = run_find()
    if result.returncode != 0:
        _run([uv, "python", "install", version])
        result = run_find()
    if result.returncode != 0:
        raise BundleError(f"no uv-managed Python {version}: {result.stderr.strip()}")
    python = Path(os.path.realpath(result.stdout.strip()))
    if _free_threaded(python):
        # `uv` returns an installed free-threaded build (`3.14t`) for `3.14`; its stdlib
        # lives in `lib/python3.14t`, which the standalone check below would reject
        raise BundleError(
            f"{python} is free-threaded (python{version}t): the bundle needs a standard "
            f'build. Set `python = "3.12"` (or another version) in [tool.pytauri-next], '
            f"or install a standard build with `uv python install {version}`"
        )
    stdlib = (
        python.parent / "Lib" / "os.py"
        if sys.platform == "win32"
        else python.parent.parent / "lib" / f"python{version}" / "os.py"
    )
    if not stdlib.is_file():
        raise BundleError(
            f"{python} is not a standalone (python-build-standalone) Python"
        )
    return python


def sitecustomize_source(entry: str) -> str:
    """`sitecustomize.py` that runs `entry` (`module:function`) when started without arguments.

    `sys.argv == [""]` only when the executable runs with no script, `-c` or `-m`,
    so `python -c ...` (e.g. multiprocessing workers) keeps working.
    """
    module, _, func = entry.partition(":")
    return f'''"""Generated by pytauri-next bundle: start the app."""

import sys

if sys.argv == [""] and not sys.flags.interactive:
    import os

    try:
        from {module} import {func} as _main

        _code = _main()
    except SystemExit as e:
        _code = e.code
    except BaseException:
        import traceback

        if sys.stderr:  # `None` without a console (Windows `pythonw`)
            traceback.print_exc()
        _code = 1
    for _stream in (sys.stdout, sys.stderr):
        if _stream:
            _stream.flush()
    # `sys.exit` is not allowed while `site` is being imported
    os._exit(_code if isinstance(_code, int) else 0)
'''


def write_icns(icons: list[Path], out: Path) -> bool:
    """Write `out` from an `.icns` icon, or convert the largest `.png` (macOS tools)."""
    for icon in icons:
        if icon.suffix == ".icns" and icon.is_file():
            shutil.copyfile(icon, out)
            return True
    pngs = [i for i in icons if i.suffix == ".png" and i.is_file()]
    if not pngs:
        return False
    src = max(pngs, key=lambda p: p.stat().st_size)
    with tempfile.TemporaryDirectory() as tmp:
        iconset = Path(tmp) / "icon.iconset"
        iconset.mkdir()
        for size in (16, 32, 64, 128, 256, 512):
            for scale in (1, 2):
                px = size * scale
                name = f"icon_{size}x{size}{'@2x' if scale == 2 else ''}.png"
                _run(
                    [
                        "sips",
                        "-z",
                        str(px),
                        str(px),
                        str(src),
                        "--out",
                        str(iconset / name),
                    ],
                    quiet=True,
                )
        _run(["iconutil", "-c", "icns", str(iconset), "-o", str(out)])
    return True


def bundle_macos(
    *,
    entry: str,
    wheel: Path,
    tauri_config: dict[str, Any],
    tauri_dir: Path,
    python_version: str,
    out_dir: Path,
    dmg: bool = True,
) -> list[Path]:
    """Build `<productName>.app` (and a `.dmg`) in `out_dir`; returns the created paths."""
    if sys.platform != "darwin":
        raise BundleError("macOS bundles can only be built on macOS")
    product = tauri_config.get("productName") or wheel.name.split("-")[0]
    version = str(tauri_config.get("version", "0.1.0"))
    identifier = tauri_config.get("identifier") or f"com.example.{product}"
    bundle_cfg: dict[str, Any] = tauri_config.get("bundle", {})

    python = find_python(python_version)
    py_root = python.parent.parent
    pyver = f"python{python_version}"

    app = out_dir / f"{product}.app"
    shutil.rmtree(app, ignore_errors=True)
    contents = app / "Contents"
    (contents / "MacOS").mkdir(parents=True)
    (contents / "Resources").mkdir()
    shutil.copytree(
        py_root / "lib", contents / "lib", symlinks=True, ignore=_STDLIB_IGNORE
    )
    exe = contents / "MacOS" / product
    shutil.copy2(python, exe)
    # next to the executable, where Tauri's shell plugin looks; never stripped by `_slim`
    sidecars = sidecar.place(_sidecars(tauri_config, tauri_dir), contents / "MacOS")

    _install(exe, wheel, contents / "lib" / pyver / "site-packages", entry)

    icons = [tauri_dir / i for i in bundle_cfg.get("icon", [])]
    has_icon = write_icns(icons, contents / "Resources" / "icon.icns")
    macos_cfg: dict[str, Any] = bundle_cfg.get("macOS", {})
    info: dict[str, Any] = {
        "CFBundleDevelopmentRegion": "en",
        "CFBundleDisplayName": product,
        "CFBundleExecutable": product,
        "CFBundleIdentifier": identifier,
        "CFBundleInfoDictionaryVersion": "6.0",
        "CFBundleName": product,
        "CFBundlePackageType": "APPL",
        "CFBundleShortVersionString": version,
        "CFBundleVersion": version,
        "LSMinimumSystemVersion": macos_cfg.get("minimumSystemVersion", "11.0"),
        "NSHighResolutionCapable": True,
    }
    if has_icon:
        info["CFBundleIconFile"] = "icon.icns"
    with (contents / "Info.plist").open("wb") as f:
        plistlib.dump(info, f)

    with _mac_signing(bundle_cfg, tauri_dir) as signing:
        _slim(contents, exe, pyver, signing)
        if sidecars:  # signed before the app: signing goes inside out
            signing.sign(sidecars, entitlements=True)
        # the binaries inside are signed by `_slim`; the main executable gets the
        # entitlements (ad hoc signature: required to run on Apple Silicon at all)
        signing.sign([app], entitlements=True)
        _run(["codesign", "--verify", "--deep", "--strict", str(app)], quiet=True)
        if not signing.adhoc:
            _notarize(app)
        created = [app]
        if dmg:
            created.append(_dmg(app, product, version, out_dir, signing))
    return created


def _dmg(
    app: Path, product: str, version: str, out_dir: Path, signing: _MacSigning
) -> Path:
    """A compressed drag-and-drop disk image of `app`, signed like it."""
    image = out_dir / f"{product}_{version}.dmg"
    image.unlink(missing_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        staging = Path(tmp)
        shutil.copytree(app, staging / app.name, symlinks=True)
        (staging / "Applications").symlink_to("/Applications")
        _run(
            [
                "hdiutil",
                "create",
                "-volname",
                product,
                "-srcfolder",
                str(staging),
                "-ov",
                "-format",
                "ULMO",  # lzma: smallest image, macOS 10.15+
                str(image),
            ],
            quiet=True,
        )
    if not signing.adhoc:
        signing.sign([image])
    return image


# --- shared by Linux and Windows ----------------------------------------------


def _meta(tauri_config: dict[str, Any], wheel: Path) -> tuple[str, str, str, str]:
    """`productName`, `version`, `identifier`, and a lowercase slug for file names."""
    product = str(tauri_config.get("productName") or wheel.name.split("-")[0])
    version = str(tauri_config.get("version", "0.1.0"))
    slug = re.sub(r"[^a-z0-9]+", "-", product.lower()).strip("-") or "app"
    identifier = str(tauri_config.get("identifier") or f"com.example.{slug}")
    return product, version, identifier, slug


def _icon(tauri_config: dict[str, Any], tauri_dir: Path, suffix: str) -> Path | None:
    """The largest icon of `bundle.icon` with `suffix`."""
    icons = [tauri_dir / i for i in tauri_config.get("bundle", {}).get("icon", [])]
    found = [i for i in icons if i.suffix == suffix and i.is_file()]
    return max(found, key=lambda p: p.stat().st_size) if found else None


def _cached_tool(name: str, url: str) -> Path:
    """Download a bundling tool once into the user cache (like tauri-cli does)."""
    cache = (
        Path(
            os.environ.get("XDG_CACHE_HOME")
            or os.environ.get("LOCALAPPDATA")
            or Path.home() / ".cache"
        )
        / "pytauri-next"
    )
    tool = cache / name
    if not tool.is_file():
        cache.mkdir(parents=True, exist_ok=True)
        print(f"downloading {url}", file=sys.stderr, flush=True)
        tmp = tool.with_suffix(".part")
        with urllib.request.urlopen(url, timeout=120) as response, tmp.open("wb") as f:
            shutil.copyfileobj(response, f)
        tmp.chmod(0o755)
        tmp.replace(tool)
    return tool


# --- Linux: .deb and AppImage -------------------------------------------------

_LINUX_ARCH = {"x86_64": ("amd64", "x86_64"), "aarch64": ("arm64", "aarch64")}
_LINUX_DEPENDS = "libwebkit2gtk-4.1-0, libgtk-3-0"


def _linux_tree(
    python: Path,
    root: Path,
    slug: str,
    wheel: Path,
    entry: str,
    pyver: str,
    sidecars: list[tuple[Path, str]],
) -> Path:
    """`root/libexec/<slug>` (the Python executable) and `root/lib/`; returns it.

    Not in `bin/`: installing the wheel writes its own `[project.gui-scripts]` there.
    """
    shutil.copytree(
        python.parent.parent / "lib", root / "lib", symlinks=True, ignore=_STDLIB_IGNORE
    )
    (root / "libexec").mkdir(parents=True)
    exe = root / "libexec" / slug  # finds `lib/` through its `$ORIGIN/../lib` rpath
    shutil.copy2(python, exe)
    sidecar.place(sidecars, exe.parent)  # next to the executable; not stripped below
    _install(exe, wheel, root / "lib" / pyver / "site-packages", entry)
    lib = root / "lib"
    _compile_and_zip(exe, lib / pyver, lib / f"{pyver.replace('.', '')}.zip")
    _drop_libpython(lib, exe)
    if shutil.which("strip"):
        binaries = [
            exe,
            *(p for p in lib.rglob("*.so*") if p.is_file() and not p.is_symlink()),
        ]
        subprocess.run(  # best effort: some files are not ELF
            ["strip", "--strip-unneeded", *map(str, binaries)],
            capture_output=True,
            check=False,
        )
    return exe


def _desktop_entry(product: str, slug: str, exec_: str) -> str:
    return (
        "[Desktop Entry]\n"
        "Type=Application\n"
        f"Name={product}\n"
        f"Exec={exec_}\n"
        f"Icon={slug}\n"
        "Terminal=false\n"
        "Categories=Utility;\n"
    )


def _ar(out: Path, members: list[tuple[str, bytes]]) -> None:
    """A `.deb` is an `ar` archive: write one without `ar` or `dpkg-deb`."""
    with out.open("wb") as f:
        f.write(b"!<arch>\n")
        for name, data in members:
            header = (
                f"{name + '/':<16}{0:<12}{0:<6}{0:<6}{'100644':<8}{len(data):<10}`\n"
            )
            f.write(header.encode())
            f.write(data)
            if len(data) % 2:
                f.write(b"\n")


def _tar_gz(root: Path) -> bytes:
    def owned_by_root(info: tarfile.TarInfo) -> tarfile.TarInfo:
        info.uid = info.gid = 0
        info.uname = info.gname = "root"
        return info

    buffer = io.BytesIO()
    # GNU format: dpkg rejects the PAX headers of Python's default format
    with tarfile.open(
        fileobj=buffer, mode="w:gz", compresslevel=9, format=tarfile.GNU_FORMAT
    ) as tar:
        for path in sorted(root.rglob("*")):
            tar.add(
                path,
                f"./{path.relative_to(root).as_posix()}",
                recursive=False,
                filter=owned_by_root,
            )
    return buffer.getvalue()


_RPM_REQUIRES = "webkit2gtk4.1, gtk3"


def _rpm(
    data: Path,
    topdir: Path,
    out_dir: Path,
    tauri_config: dict[str, Any],
    slug: str,
    version: str,
) -> Path:
    """An `.rpm` of the files in `data` (built with `rpmbuild`)."""
    rpmbuild = shutil.which("rpmbuild")
    if rpmbuild is None:
        raise BundleError(
            "rpmbuild is required for the .rpm bundle (apt install rpm / dnf install rpm-build)"
        )
    files = "\n".join(
        f'"/{p.relative_to(data).as_posix()}"'
        for p in sorted(data.glob("usr/*/*"))
        if p.relative_to(data).parts[1] != "share"
    )
    share = "\n".join(
        f'"/{p.relative_to(data).as_posix()}"'
        for p in sorted((data / "usr" / "share").rglob("*"))
        if p.is_file()
    )
    summary = str(
        tauri_config.get("shortDescription") or tauri_config.get("productName") or slug
    )
    spec = topdir / f"{slug}.spec"
    topdir.mkdir(parents=True)
    spec.write_text(
        f"""Name: {slug}
Version: {version.replace("-", "~")}
Release: 1
Summary: {summary}
License: Proprietary
Requires: {_RPM_REQUIRES}
AutoReqProv: no
%global debug_package %{{nil}}
%global __os_install_post %{{nil}}
%global _build_id_links none

%description
{summary}

%install
cp -a "{data}/." "%{{buildroot}}/"

%files
{files}
{share}
""",
        "utf-8",
    )
    out_dir.mkdir(parents=True, exist_ok=True)
    _run(
        [
            rpmbuild,
            "-bb",
            "--define",
            f"_topdir {topdir}",
            "--define",
            f"_rpmdir {out_dir}",
            "--define",
            "_build_name_fmt %%{NAME}-%%{VERSION}-%%{RELEASE}.%%{ARCH}.rpm",
            str(spec),
        ],
        quiet=True,
    )
    (rpm,) = out_dir.glob(f"{slug}-{version.replace('-', '~')}-1.*.rpm")
    return rpm


def bundle_linux(  # noqa: PLR0915
    *,
    entry: str,
    wheel: Path,
    tauri_config: dict[str, Any],
    tauri_dir: Path,
    python_version: str,
    out_dir: Path,
    bundles: Sequence[str] = ("deb", "appimage"),
) -> list[Path]:
    """Build a `.deb`, an `.rpm` and/or an AppImage in `out_dir/<kind>/`."""
    if not sys.platform.startswith("linux"):
        raise BundleError("Linux bundles can only be built on Linux")
    product, version, _, slug = _meta(tauri_config, wheel)
    deb_arch, appimage_arch = _LINUX_ARCH.get(
        platform.machine(), (platform.machine(), platform.machine())
    )
    python = find_python(python_version)
    pyver = f"python{python_version}"
    png = _icon(tauri_config, tauri_dir, ".png")
    sidecars = _sidecars(tauri_config, tauri_dir)
    created: list[Path] = []

    with tempfile.TemporaryDirectory() as tmp:
        # the files installed under /usr, shared by the .deb and the .rpm
        data = Path(tmp) / "data"
        if "deb" in bundles or "rpm" in bundles:
            app_root = data / "usr" / "lib" / slug
            _linux_tree(python, app_root, slug, wheel, entry, pyver, sidecars)
            launcher = data / "usr" / "bin" / slug
            launcher.parent.mkdir(parents=True)
            launcher.write_text(
                f'#!/bin/sh\nexec /usr/lib/{slug}/libexec/{slug} "$@"\n', "utf-8"
            )
            launcher.chmod(0o755)
            share = data / "usr" / "share"
            (share / "applications").mkdir(parents=True)
            (share / "applications" / f"{slug}.desktop").write_text(
                _desktop_entry(product, slug, slug), "utf-8"
            )
            if png is not None:
                icon_dir = share / "icons" / "hicolor" / "512x512" / "apps"
                icon_dir.mkdir(parents=True)
                shutil.copyfile(png, icon_dir / f"{slug}.png")

        if "rpm" in bundles:
            created.append(
                _rpm(
                    data,
                    Path(tmp) / "rpmbuild",
                    out_dir / "rpm",
                    tauri_config,
                    slug,
                    version,
                )
            )

        if "deb" in bundles:
            size_kb = (
                sum(p.stat().st_size for p in data.rglob("*") if p.is_file()) // 1024
            )
            control = (
                f"Package: {slug}\n"
                f"Version: {version}\n"
                f"Architecture: {deb_arch}\n"
                f"Installed-Size: {size_kb}\n"
                f"Depends: {_LINUX_DEPENDS}\n"
                f"Maintainer: {product}\n"
                f"Description: {tauri_config.get('shortDescription') or product}\n"
            )
            control_dir = Path(tmp) / "control"
            control_dir.mkdir()
            (control_dir / "control").write_text(control, "utf-8")
            deb = out_dir / "deb" / f"{slug}_{version}_{deb_arch}.deb"
            deb.parent.mkdir(parents=True, exist_ok=True)
            _ar(
                deb,
                [
                    ("debian-binary", b"2.0\n"),
                    ("control.tar.gz", _tar_gz(control_dir)),
                    ("data.tar.gz", _tar_gz(data)),
                ],
            )
            created.append(deb)

        if "appimage" in bundles:
            appdir = Path(tmp) / f"{slug}.AppDir"
            _linux_tree(python, appdir / "usr", slug, wheel, entry, pyver, sidecars)
            apprun = appdir / "AppRun"
            apprun.write_text(
                '#!/bin/sh\nHERE="$(dirname "$(readlink -f "$0")")"\n'
                f'exec "$HERE/usr/libexec/{slug}" "$@"\n',
                "utf-8",
            )
            apprun.chmod(0o755)
            (appdir / f"{slug}.desktop").write_text(
                _desktop_entry(product, slug, slug), "utf-8"
            )
            if png is None:
                raise BundleError("an AppImage needs a .png in bundle.icon")
            shutil.copyfile(png, appdir / f"{slug}.png")
            tool = _cached_tool(
                f"appimagetool-{appimage_arch}.AppImage",
                "https://github.com/AppImage/appimagetool/releases/download/continuous/"
                f"appimagetool-{appimage_arch}.AppImage",
            )
            image = out_dir / "appimage" / f"{slug}_{version}_{appimage_arch}.AppImage"
            image.parent.mkdir(parents=True, exist_ok=True)
            env = {**os.environ, "ARCH": appimage_arch, "APPIMAGE_EXTRACT_AND_RUN": "1"}
            code = subprocess.run(
                [str(tool), "--no-appstream", str(appdir), str(image)],
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )
            if code.returncode != 0:
                raise BundleError(f"appimagetool failed:\n{code.stdout}{code.stderr}")
            created.append(image)
    return created


# --- Windows: the app folder and an NSIS installer ----------------------------

_WINDOWS_IGNORE = shutil.ignore_patterns(
    "include", "libs", "Scripts", "share", "NEWS.txt"
)
_RCEDIT = "https://github.com/electron/rcedit/releases/download/v2.0.0/rcedit-x64.exe"
_NSIS = """Unicode true
!include "MUI2.nsh"
!include "LogicLib.nsh"
!include "FileFunc.nsh"
Name "{product}"
OutFile "{out}"
InstallDir "$LOCALAPPDATA\\Programs\\{product}"
RequestExecutionLevel user
{icon}
!define MUI_FINISHPAGE_RUN "$INSTDIR\\{product}.exe"
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "English"

!define UNINSTALL_KEY "Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\{identifier}"

; options passed by the updater: /P passive, /S silent, /R restart, /UPDATE
Function .onInit
  ${{GetParameters}} $R0
  ClearErrors
  ${{GetOptions}} $R0 "/P" $R1
  ${{IfNot}} ${{Errors}}
    SetSilent silent
  ${{EndIf}}
  ClearErrors
  ${{GetOptions}} $R0 "/UPDATE" $R1
  ${{IfNot}} ${{Errors}}
    Sleep 2000 ; let the running app exit and release its files
  ${{EndIf}}
FunctionEnd

Section
{webview2}
  SetOutPath "$INSTDIR"
  File /r "{source}\\*"
  WriteUninstaller "$INSTDIR\\uninstall.exe"
  CreateShortcut "$SMPROGRAMS\\{product}.lnk" "$INSTDIR\\{product}.exe"
  CreateShortcut "$DESKTOP\\{product}.lnk" "$INSTDIR\\{product}.exe"
  WriteRegStr HKCU "${{UNINSTALL_KEY}}" "DisplayName" "{product}"
  WriteRegStr HKCU "${{UNINSTALL_KEY}}" "DisplayVersion" "{version}"
  WriteRegStr HKCU "${{UNINSTALL_KEY}}" "DisplayIcon" "$INSTDIR\\{product}.exe"
  WriteRegStr HKCU "${{UNINSTALL_KEY}}" "UninstallString" '"$INSTDIR\\uninstall.exe"'
  WriteRegDWORD HKCU "${{UNINSTALL_KEY}}" "NoModify" 1
  WriteRegDWORD HKCU "${{UNINSTALL_KEY}}" "NoRepair" 1
  ${{GetParameters}} $R0
  ClearErrors
  ${{GetOptions}} $R0 "/R" $R1
  ${{IfNot}} ${{Errors}}
    Exec '"$INSTDIR\\{product}.exe"'
  ${{EndIf}}
SectionEnd

Section "Uninstall"
  Delete "$SMPROGRAMS\\{product}.lnk"
  Delete "$DESKTOP\\{product}.lnk"
  RMDir /r "$INSTDIR"
  DeleteRegKey HKCU "${{UNINSTALL_KEY}}"
SectionEnd
"""


def _signtool() -> str | None:
    found = shutil.which("signtool")
    if found:
        return found
    kits = (
        Path(os.environ.get("PROGRAMFILES(X86)", r"C:\Program Files (x86)"))
        / "Windows Kits"
        / "10"
        / "bin"
    )
    arch = "arm64" if platform.machine() == "ARM64" else "x64"
    candidates = sorted(kits.glob(f"10.*/{arch}/signtool.exe"))
    return str(candidates[-1]) if candidates else None


def sign_command(command: Any) -> Any:
    """`bundle.windows.signCommand`: `"tool sign %1"`, or `{ cmd, args }`; `%1` is the file.

    It runs on any OS (e.g. `osslsigncode` on Linux), once per file to sign.
    """
    import shlex  # noqa: PLC0415

    if isinstance(command, str):
        argv = shlex.split(command, posix=os.name != "nt")
    elif isinstance(command, dict) and isinstance(command.get("cmd"), str):
        argv = [command["cmd"], *map(str, command.get("args", []))]
    else:
        raise BundleError(
            'bundle.windows.signCommand: a string, or { cmd = "...", args = [...] }'
        )
    if not any("%1" in a for a in argv):
        raise BundleError(
            "bundle.windows.signCommand: put %1 where the file to sign goes"
        )

    def sign(path: Path) -> None:
        _run([a.replace("%1", str(path)) for a in argv], quiet=True)

    return sign


def _windows_signer(tauri_config: dict[str, Any]) -> Any:
    """`signtool sign` with the configured certificate, or `None` to not sign.

    Like tauri-cli: `bundle.windows.certificateThumbprint` (a certificate of the
    Windows certificate store), `digestAlgorithm` (default `sha256`) and
    `timestampUrl`; or, for CI, `WINDOWS_CERTIFICATE` (base64 `.pfx`) and
    `WINDOWS_CERTIFICATE_PASSWORD`; or `signCommand`, a command of your own (a key in
    a cloud HSM: Azure Trusted Signing, DigiCert KeyLocker...), where `%1` is the file.
    """
    windows_cfg: dict[str, Any] = tauri_config.get("bundle", {}).get("windows", {})
    command = windows_cfg.get("signCommand")
    if command:
        return sign_command(command)
    thumbprint = windows_cfg.get("certificateThumbprint")
    pfx = os.environ.get("WINDOWS_CERTIFICATE")
    if not thumbprint and not pfx:
        return None
    signtool = _signtool()
    if signtool is None:
        raise BundleError("signtool is required to sign: install the Windows SDK")
    args = [signtool, "sign", "/fd", str(windows_cfg.get("digestAlgorithm", "sha256"))]
    timestamp = windows_cfg.get("timestampUrl")
    if timestamp:
        args += ["/tr", str(timestamp), "/td", "sha256"]
    if pfx:
        import base64  # noqa: PLC0415

        certificate = Path(tempfile.mkdtemp()) / "certificate.pfx"
        certificate.write_bytes(base64.b64decode(pfx))
        args += [
            "/f",
            str(certificate),
            "/p",
            os.environ.get("WINDOWS_CERTIFICATE_PASSWORD", ""),
        ]
    else:
        args += ["/sha1", str(thumbprint)]

    def sign(path: Path) -> None:
        _run([*args, str(path)], quiet=True)

    return sign


_WEBVIEW2_BOOTSTRAPPER = "https://go.microsoft.com/fwlink/p/?LinkId=2124703"
_WEBVIEW2_KEY = "Microsoft\\EdgeUpdate\\Clients\\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}"


def _webview2_section(tauri_config: dict[str, Any]) -> str:
    """NSIS lines installing the WebView2 runtime when it is missing (old Windows 10).

    Like tauri-cli's `bundle.windows.webviewInstallMode`: `embedBootstrapper` (default
    here: Microsoft's 1.7 MB web installer ships in the setup) or `skip`.
    """
    mode = (
        tauri_config.get("bundle", {})
        .get("windows", {})
        .get("webviewInstallMode", {})
        .get("type", "embedBootstrapper")
    )
    if mode == "skip":
        return ""
    if mode != "embedBootstrapper":
        raise BundleError(f"webviewInstallMode {mode!r}: use embedBootstrapper or skip")
    bootstrapper = _cached_tool(
        "MicrosoftEdgeWebview2Setup.exe", _WEBVIEW2_BOOTSTRAPPER
    )
    key = _WEBVIEW2_KEY
    return f"""  ; WebView2: preinstalled on Windows 11 and recent Windows 10
  ReadRegStr $0 HKLM "SOFTWARE\\WOW6432Node\\{key}" "pv"
  ${{If}} $0 == ""
    ReadRegStr $0 HKLM "SOFTWARE\\{key}" "pv"
  ${{EndIf}}
  ${{If}} $0 == ""
    ReadRegStr $0 HKCU "Software\\{key}" "pv"
  ${{EndIf}}
  ${{If}} $0 == ""
  ${{OrIf}} $0 == "0.0.0.0"
    DetailPrint "Installing the WebView2 runtime..."
    InitPluginsDir
    SetOutPath "$PLUGINSDIR"
    File "{bootstrapper}"
    ExecWait '"$PLUGINSDIR\\MicrosoftEdgeWebview2Setup.exe" /silent /install' $1
    DetailPrint "WebView2 installer exited with $1"
  ${{EndIf}}"""


_WXS = """<Wix xmlns="http://wixtoolset.org/schemas/v4/wxs">
  <Package Name="{product}" Manufacturer="{manufacturer}" Version="{version}"
           UpgradeCode="{upgrade_code}" Scope="perMachine" Compressed="yes">
    <MajorUpgrade DowngradeErrorMessage="A newer version of {product} is already installed." />
    <MediaTemplate EmbedCab="yes" />
{icon}
    <StandardDirectory Id="ProgramFiles64Folder">
      <Directory Id="INSTALLFOLDER" Name="{product}" />
    </StandardDirectory>
    <StandardDirectory Id="ProgramMenuFolder">
      <Component Id="StartMenuShortcut">
        <Shortcut Id="AppShortcut" Name="{product}" Target="[INSTALLFOLDER]{product}.exe"
                  WorkingDirectory="INSTALLFOLDER" />
        <RegistryValue Root="HKLM" Key="Software\\{identifier}" Name="installed"
                       Type="integer" Value="1" KeyPath="yes" />
      </Component>
    </StandardDirectory>
    <Feature Id="Main">
      <Files Directory="INSTALLFOLDER" Include="{source}\\**" />
      <ComponentRef Id="StartMenuShortcut" />
    </Feature>
  </Package>
</Wix>
"""


def _msi(
    root: Path,
    out_dir: Path,
    tauri_config: dict[str, Any],
    product: str,
    version: str,
    identifier: str,
    ico: Path | None,
    arch: str,
) -> Path:
    """A per-machine MSI of the app folder `root` (WiX 5 or 6; WiX 7 needs a paid EULA)."""
    import uuid  # noqa: PLC0415
    from xml.sax.saxutils import escape  # noqa: PLC0415

    wix = shutil.which("wix")
    if wix is None:
        raise BundleError(
            "WiX 6 is required for the .msi bundle: dotnet tool install --global wix --version 6.0.2"
        )
    # MSI versions are numeric: major.minor.build
    numbers = re.findall(r"\d+", version)[:3]
    msi_version = ".".join([*numbers, "0", "0", "0"][:3])
    publisher = str(tauri_config.get("publisher") or product)
    out_dir.mkdir(parents=True, exist_ok=True)
    wxs = out_dir / "app.wxs"
    wxs.write_text(
        _WXS.format(
            product=escape(product, {'"': "&quot;"}),
            manufacturer=escape(publisher, {'"': "&quot;"}),
            version=msi_version,
            # the same for every version of the app: newer MSIs replace older ones
            upgrade_code=uuid.uuid5(uuid.NAMESPACE_DNS, identifier),
            identifier=escape(identifier),
            source=root,
            icon=(
                f'    <Icon Id="AppIcon" SourceFile="{ico}" />\n'
                '    <Property Id="ARPPRODUCTICON" Value="AppIcon" />'
                if ico
                else ""
            ),
        ),
        "utf-8",
    )
    msi = out_dir / f"{product}_{version}_{arch}_en-US.msi"
    _run(
        [
            wix,
            "build",
            str(wxs),
            "-arch",
            "arm64" if arch == "arm64" else "x64",
            "-o",
            str(msi),
        ]
    )
    return msi


def _makensis() -> str | None:
    found = shutil.which("makensis")
    if found:
        return found
    for base in (os.environ.get("PROGRAMFILES(X86)"), os.environ.get("PROGRAMFILES")):
        if base and (Path(base) / "NSIS" / "makensis.exe").is_file():
            return str(Path(base) / "NSIS" / "makensis.exe")
    return None


def bundle_windows(  # noqa: C901
    *,
    entry: str,
    wheel: Path,
    tauri_config: dict[str, Any],
    tauri_dir: Path,
    python_version: str,
    out_dir: Path,
    bundles: Sequence[str] = ("app", "nsis"),
) -> list[Path]:
    """Build `out_dir/app/<productName>/<productName>.exe`, an NSIS installer and an MSI."""
    if sys.platform != "win32":
        raise BundleError("Windows bundles can only be built on Windows")
    product, version, identifier, _ = _meta(tauri_config, wheel)
    arch = {"AMD64": "x64", "ARM64": "arm64"}.get(
        platform.machine(), platform.machine()
    )
    python = find_python(python_version)
    root = out_dir / "app" / product
    shutil.rmtree(root, ignore_errors=True)

    def ignore(directory: str, names: list[str]) -> set[str]:
        return set(_STDLIB_IGNORE(directory, names)) | set(
            _WINDOWS_IGNORE(directory, names)
        )

    shutil.copytree(python.parent, root, ignore=ignore)
    python_exe = root / "python.exe"  # kept: installs, and runs `python.exe script.py`
    _install(python_exe, wheel, root / "Lib" / "site-packages", entry)
    _compile_and_zip(
        python_exe, root / "Lib", root / f"python{python_version.replace('.', '')}.zip"
    )
    # the app: `pythonw.exe` (no console) under the product name, next to its DLLs
    exe = root / f"{product}.exe"
    shutil.copy2(root / "pythonw.exe", exe)
    ico = _icon(tauri_config, tauri_dir, ".ico")
    if ico is not None:
        try:
            rcedit = _cached_tool("rcedit-x64.exe", _RCEDIT)
            _run(
                [
                    str(rcedit),
                    str(exe),
                    "--set-icon",
                    str(ico),
                    "--set-version-string",
                    "ProductName",
                    product,
                    "--set-version-string",
                    "FileDescription",
                    product,
                    "--set-file-version",
                    version,
                    "--set-product-version",
                    version,
                ],
                quiet=True,
            )
        except (OSError, BundleError) as e:  # cosmetic: keep the Python icon
            print(
                f"warning: could not set the icon of {exe.name}: {e}", file=sys.stderr
            )
    sign = _windows_signer(tauri_config)
    if sign is not None:
        sign(exe)
    for placed in sidecar.place(_sidecars(tauri_config, tauri_dir), root):
        if sign is not None:
            sign(placed)
    created = [root] if "app" in bundles else []

    if "nsis" in bundles:
        makensis = _makensis()
        if makensis is None:
            raise BundleError(
                "NSIS is required for the installer: https://nsis.sourceforge.io"
            )
        setup = out_dir / "nsis" / f"{product}_{version}_{arch}-setup.exe"
        setup.parent.mkdir(parents=True, exist_ok=True)
        script = out_dir / "nsis" / "installer.nsi"
        script.write_text(
            _NSIS.format(
                product=product,
                version=version,
                identifier=identifier,
                out=setup,
                source=root,
                icon=f'!define MUI_ICON "{ico}"\n!define MUI_UNICON "{ico}"'
                if ico
                else "",
                webview2=_webview2_section(tauri_config),
            ),
            "utf-8",
        )
        _run([makensis, "/V2", str(script)])
        if sign is not None:
            sign(setup)
        created.append(setup)

    if "msi" in bundles:
        msi = _msi(
            root, out_dir / "msi", tauri_config, product, version, identifier, ico, arch
        )
        if sign is not None:
            sign(msi)
        created.append(msi)
    return created


# --- updater artifacts --------------------------------------------------------

_UPDATER_OS = {"darwin": "darwin", "win32": "windows"}
_UPDATER_ARCH = {
    "x86_64": "x86_64",
    "amd64": "x86_64",
    "arm64": "aarch64",
    "aarch64": "aarch64",
}


def updater_target() -> str:
    """The `latest.json` platform key of this machine, e.g. `darwin-aarch64`."""
    os_name = _UPDATER_OS.get(sys.platform, "linux")
    machine = platform.machine().lower()
    return f"{os_name}-{_UPDATER_ARCH.get(machine, machine)}"


def updater_artifacts(
    created: Sequence[Path],
    *,
    tauri_config: dict[str, Any],
    out_dir: Path,
    key: Any,
    base_url: str | None,
    notes: str = "",
) -> list[Path]:
    """Sign the update payload of `created` and write `out_dir/latest.json`.

    The payload is what the updater plugin installs: `<App>.app.tar.gz` on macOS, the
    AppImage on Linux, the NSIS `setup.exe` on Windows. `key` is a
    `pytauri_next_cli.signer.SecretKey`.
    """
    import datetime  # noqa: PLC0415
    import json  # noqa: PLC0415
    from urllib.parse import quote  # noqa: PLC0415

    from pytauri_next_cli.signer import sign_file  # noqa: PLC0415

    # the target the updater asks for, and its payload
    payloads: dict[str, Path] = {}
    for path in created:
        if path.suffix == ".app":
            payload = path.with_name(f"{path.name}.tar.gz")
            with tarfile.open(payload, "w:gz", format=tarfile.GNU_FORMAT) as tar:
                tar.add(path, path.name)
            payloads[updater_target()] = payload
        elif path.suffix == ".AppImage" or path.name.endswith("-setup.exe"):
            payloads[updater_target()] = path
        elif path.suffix == ".deb":
            # apps installed from the .deb check with `target: "linux-<arch>-deb"`
            payloads[f"{updater_target()}-deb"] = path
    if not payloads:
        raise BundleError(
            "no updater payload: build the `app` (macOS), `appimage` or `deb` (Linux) "
            "or `nsis` (Windows) bundle"
        )
    platforms: dict[str, dict[str, str]] = {}
    files: list[Path] = []
    for target, payload in payloads.items():
        url = (
            f"{base_url.rstrip('/')}/{quote(payload.name)}"
            if base_url
            else payload.name
        )
        platforms[target] = {"signature": sign_file(payload, key), "url": url}
        files += [payload, Path(f"{payload}.sig")]
    manifest = {
        "version": str(tauri_config.get("version", "0.1.0")),
        "notes": notes,
        "pub_date": datetime.datetime.now(datetime.timezone.utc).isoformat(
            timespec="seconds"
        ),
        "platforms": platforms,
    }
    latest = out_dir / "latest.json"
    latest.write_text(json.dumps(manifest, indent=2) + "\n", "utf-8")
    return [*files, latest]
