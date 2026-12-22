"""See: <https://setuptools-rust.readthedocs.io/en/latest/setuppy_tutorial.html>"""

import platform
import sys
import sysconfig
from os import environ, getenv

from packaging.tags import sys_tags
from setuptools import setup
from setuptools_rust import RustExtension

PYTAURI_STANDALONE = getenv("PYTAURI_STANDALONE") == "1"
"""Instead of building pytauri as a extension module file, it will be loaded in memory through Rust's `append_ext_mod`"""


# Smaller extension module, as it ships in every app. Set here, not only in the
# workspace `Cargo.toml`: wheels are built from the sdist, outside the workspace.
for _key, _value in {
    "LTO": "true",
    "CODEGEN_UNITS": "1",
    "OPT_LEVEL": "s",
    "STRIP": "true",
}.items():
    environ.setdefault(f"CARGO_PROFILE_RELEASE_{_key}", _value)

ABI3 = not sysconfig.get_config_var("Py_GIL_DISABLED")
"""Build one `abi3` wheel per platform for CPython >= 3.10 (not possible for free-threaded builds)."""


def _plat_name() -> str:
    """Platform tag of the wheel.

    - Linux: `manylinux_{glibc}_{arch}` from the running glibc. `next(sys_tags())`
      can yield a plain `linux_{arch}` tag, which PyPI rejects.
    - macOS: follow `MACOSX_DEPLOYMENT_TARGET` when set (rustc honors it too),
      otherwise the running OS version would make the wheel require that version;
      and `CARGO_BUILD_TARGET` when cross-compiling (e.g. arm64 on an Intel runner).
    """
    plat = next(sys_tags()).platform
    machine = platform.machine()
    cross = getenv("CARGO_BUILD_TARGET", "")
    if sys.platform == "darwin" and cross.endswith("-apple-darwin"):
        machine = {"aarch64": "arm64"}.get(cross.split("-")[0], cross.split("-")[0])
        plat = f"{plat.rsplit('_', 1)[0]}_{machine}"
    if sys.platform.startswith("linux") and plat.startswith("linux_"):
        libc, version = platform.libc_ver()
        if libc == "glibc" and version:
            major, minor = version.split(".")[:2]
            plat = f"manylinux_{major}_{minor}_{machine}"
    elif sys.platform == "darwin":
        target = getenv("MACOSX_DEPLOYMENT_TARGET")
        if target:
            major, _, minor = target.partition(".")
            plat = f"macosx_{major}_{minor or 0}_{machine}"
    return plat


setup(
    rust_extensions=[
        RustExtension(
            # set `target` the same as `[project.entry-points.pytauri.ext_mod]` in `pyproject.toml`
            target="pytauri_wheel.ext_mod",
            # It is recommended to set other features in `Cargo.toml`, except following features:
            features=[
                # see: <https://pyo3.rs/v0.23.3/building-and-distribution.html#the-extension-module-feature>,
                # required to build the extension module
                "pyo3/extension-module",
                # This feature tells Tauri to use embedded frontend assets instead of using a frontend development server.
                # Usually this feature is enabled by `tauri-cli`, here we enable it manually.
                "tauri/custom-protocol",
                *(["pyo3/abi3-py310"] if ABI3 else []),
            ],
            py_limited_api="auto",
        )
    ]
    if not PYTAURI_STANDALONE
    else [],
    # ref:
    # - <https://stackoverflow.com/a/75010995>
    # - <https://github.com/pypa/setuptools/blob/e7c42a0efab982c355667f7cf7ced3bc72f3c7c7/setuptools/command/bdist_wheel.py#L146-L150>
    # - <https://setuptools-rust.readthedocs.io/en/v1.11.0/building_wheels.html#building-for-abi3>
    options={
        "bdist_wheel": {
            # `next(sys_tags()).platform` is usually `manylinux_x_y_{arch}`.
            #
            # `setuptools` usually only assigns `linux_{arch}`, so we need to specify it manually.
            # Although `pytauri-wheel` does not actually comply with the manylinux policy (it link to system webkit lib),
            # we will document these system libs in the README, so it's not a problem.
            "plat_name": _plat_name(),
            **({"py_limited_api": "cp310"} if ABI3 else {}),
        },
    },
)
