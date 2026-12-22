"""`pytauri-next bundle`: a standalone app with an embedded Python, without Rust.

macOS layout (`<productName>.app`):

```text
Contents/
  Info.plist
  MacOS/<productName>      # the Python executable itself, so macOS ties it to the bundle
  lib/libpython3.X.dylib   # python-build-standalone, found via @executable_path/../lib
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
from collections.abc import Sequence
from pathlib import Path
from typing import Any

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
    "thread2*",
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
    (site_packages / "sitecustomize.py").write_text(
        sitecustomize_source(entry), "utf-8"
    )


def _slim(contents: Path, exe: Path, pyver: str) -> None:
    """macOS: bytecode only, zipped standard library, stripped and re-signed binaries."""
    lib = contents / "lib"
    _compile_and_zip(exe, lib / pyver, lib / f"{pyver.replace('.', '')}.zip")
    machos = [exe, *lib.rglob("*.so"), *lib.rglob("*.dylib")]
    machos = [m for m in machos if m.is_file() and not m.is_symlink()]
    # stripping invalidates signatures: each binary is re-signed (ad hoc) below
    _run(["strip", "-x", *map(str, machos)], quiet=True)
    _run(["codesign", "--force", "--sign", "-", *map(str, machos)], quiet=True)


class BundleError(Exception):
    """A bundling error reported to the user."""


def _run(args: Sequence[str], *, cwd: Path | None = None, quiet: bool = False) -> None:
    code = subprocess.run(
        list(args), cwd=cwd, capture_output=quiet, check=False
    ).returncode
    if code != 0:
        raise BundleError(f"`{' '.join(args)}` failed with code {code}")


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


def _icns(icons: list[Path], out: Path) -> bool:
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

    _install(exe, wheel, contents / "lib" / pyver / "site-packages", entry)

    icons = [tauri_dir / i for i in bundle_cfg.get("icon", [])]
    has_icon = _icns(icons, contents / "Resources" / "icon.icns")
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

    _slim(contents, exe, pyver)

    # ad-hoc signature: required to run on Apple Silicon once files were added
    _run(["codesign", "--force", "--deep", "--sign", "-", str(app)], quiet=True)
    created = [app]

    if dmg:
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
        created.append(image)
    return created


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
    python: Path, root: Path, slug: str, wheel: Path, entry: str, pyver: str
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
    _install(exe, wheel, root / "lib" / pyver / "site-packages", entry)
    lib = root / "lib"
    _compile_and_zip(exe, lib / pyver, lib / f"{pyver.replace('.', '')}.zip")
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
    """Build a `.deb` and/or an AppImage in `out_dir/<kind>/`; returns the created paths."""
    if not sys.platform.startswith("linux"):
        raise BundleError("Linux bundles can only be built on Linux")
    product, version, _, slug = _meta(tauri_config, wheel)
    deb_arch, appimage_arch = _LINUX_ARCH.get(
        platform.machine(), (platform.machine(), platform.machine())
    )
    python = find_python(python_version)
    pyver = f"python{python_version}"
    png = _icon(tauri_config, tauri_dir, ".png")
    created: list[Path] = []

    with tempfile.TemporaryDirectory() as tmp:
        if "deb" in bundles:
            data = Path(tmp) / "deb"
            app_root = data / "usr" / "lib" / slug
            _linux_tree(python, app_root, slug, wheel, entry, pyver)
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
            _linux_tree(python, appdir / "usr", slug, wheel, entry, pyver)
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

Section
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
SectionEnd

Section "Uninstall"
  Delete "$SMPROGRAMS\\{product}.lnk"
  Delete "$DESKTOP\\{product}.lnk"
  RMDir /r "$INSTDIR"
  DeleteRegKey HKCU "${{UNINSTALL_KEY}}"
SectionEnd
"""


def _makensis() -> str | None:
    found = shutil.which("makensis")
    if found:
        return found
    for base in (os.environ.get("PROGRAMFILES(X86)"), os.environ.get("PROGRAMFILES")):
        if base and (Path(base) / "NSIS" / "makensis.exe").is_file():
            return str(Path(base) / "NSIS" / "makensis.exe")
    return None


def bundle_windows(
    *,
    entry: str,
    wheel: Path,
    tauri_config: dict[str, Any],
    tauri_dir: Path,
    python_version: str,
    out_dir: Path,
    bundles: Sequence[str] = ("app", "nsis"),
) -> list[Path]:
    """Build `out_dir/app/<productName>/<productName>.exe` and an NSIS installer."""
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
            ),
            "utf-8",
        )
        _run([makensis, "/V2", str(script)])
        created.append(setup)
    return created
