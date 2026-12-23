"""Pick the precompiled extension module among the workspace apps."""

import os

os.environ.setdefault("_PYTAURI_DIST", "pytauri-next-wheel")

pytest_plugins = ["pytauri_wheel.testing"]
