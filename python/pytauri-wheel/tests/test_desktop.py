"""Desktop runtime: windows, a second window, a menu and a tray icon.

These need a graphical session (they create real native objects, they do not run
the event loop). Run them with `PYTAURI_DESKTOP_TESTS=1 uv run pytest tests/test_desktop.py`.
"""

import os
from collections.abc import Iterator
from pathlib import Path

import pytest
from pytauri import WebviewUrl
from pytauri.menu import Menu
from pytauri.tray import TrayIcon
from pytauri.webview import WebviewWindow, WebviewWindowBuilder
from pytauri_wheel.lib import builder_factory, context_factory

pytestmark = pytest.mark.skipif(
    os.environ.get("PYTAURI_DESKTOP_TESTS") != "1",
    reason="set PYTAURI_DESKTOP_TESTS=1 (needs a graphical session)",
)

_TAURI_DIR = Path(__file__).resolve().parents[3] / "tests" / "pytauri-test"


@pytest.fixture(scope="module")
def app_handle() -> Iterator[object]:
    app = builder_factory().build(
        invoke_handler=None,
        context=context_factory(_TAURI_DIR),
    )
    return app.handle()


def test_main_window(app_handle: object) -> None:
    win = WebviewWindowBuilder.build(
        app_handle,  # pyright: ignore[reportArgumentType]
        "main-probe",
        WebviewUrl.External("https://example.com"),
        title="main probe",
    )
    assert isinstance(win, WebviewWindow)


def test_second_window_has_its_own_label(app_handle: object) -> None:
    win = WebviewWindowBuilder.build(
        app_handle,  # pyright: ignore[reportArgumentType]
        "second-probe",
        WebviewUrl.External("https://example.com"),
        title="second probe",
    )
    assert win.label() == "second-probe"


def test_menu_and_tray(app_handle: object) -> None:
    assert Menu(app_handle) is not None  # pyright: ignore[reportArgumentType]
    assert TrayIcon(app_handle) is not None  # pyright: ignore[reportArgumentType]
