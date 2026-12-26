"""iOS: the Xcode project follows `app.toml`; native modules become frameworks."""

import http.server
import plistlib
import shutil
import subprocess
import sys
import threading
import urllib.request
from pathlib import Path

import pytest
from pytauri_next_cli import _ios_python, _lan, ios
from pytauri_next_cli._ios_python import SLICES, IosError, Settings
from pytauri_next_cli.plugin import new_plugin


def _app(root: Path, plugins: str = "", settings: str = "") -> Path:
    (root / "pyproject.toml").write_text(
        f"[project]\nname = 'x'\n[tool.pytauri-next.ios]\n{settings}", "utf-8"
    )
    app = root / "src-python" / "x"
    app.mkdir(parents=True, exist_ok=True)
    (app / "app.toml").write_text(
        'productName = "My app"\nversion = "1.2.3"\nidentifier = "com.example.my_app"\n'
        f"{plugins}",
        "utf-8",
    )
    return app


def _swift(site: Path, name: str, extra: str = "") -> None:
    directory = site / name / "ios"
    directory.mkdir(parents=True)
    (directory / "plugin.toml").write_text(
        f'name = "{name}"\nclass = "P{name}"\n{extra}', "utf-8"
    )
    (directory / "P.swift").write_text("", "utf-8")


def test_the_project_follows_the_app(tmp_path: Path) -> None:
    app = _app(tmp_path, settings='orientation = "landscape"\nteam = "ABCDEFGHIJ"\n')
    runtime = tmp_path / "runtime"
    (runtime / "swift").mkdir(parents=True)
    (runtime / "swift" / "main.swift").write_text("", "utf-8")
    _swift(
        tmp_path / "site", "camera", '[info]\nNSCameraUsageDescription = "Pictures"\n'
    )
    plugins = ios.find_native(tmp_path / "site", {})

    def sync() -> Path:
        return ios.sync_host(tmp_path, app, plugins=plugins, runtime=runtime)

    host = sync()
    config = (host / ".pytauri" / "app.xcconfig").read_text("utf-8")
    assert "PRODUCT_BUNDLE_IDENTIFIER = com.example.my-app\n" in config
    assert "MARKETING_VERSION = 1.2.3\n" in config
    assert "DEVELOPMENT_TEAM = ABCDEFGHIJ\n" in config
    info = plistlib.loads((host / ".pytauri" / "Info.plist").read_bytes())
    assert info["CFBundleDisplayName"] == "My app"
    assert info["NSCameraUsageDescription"] == "Pictures"
    assert info["UISupportedInterfaceOrientations"] == [
        "UIInterfaceOrientationLandscapeLeft",
        "UIInterfaceOrientationLandscapeRight",
    ]
    swift = host / ".pytauri" / "swift"
    assert '"camera": Pcamera.self' in (swift / "Plugins.swift").read_text("utf-8")
    assert (swift / "main.swift").is_file()
    assert (swift / "plugins" / "camera" / "P.swift").is_file()
    assert "src-ios/.pytauri/" in (tmp_path / ".gitignore").read_text("utf-8")

    # nothing changed: nothing is written, or Xcode would build again
    before = {p: p.stat().st_mtime_ns for p in host.rglob("*") if p.is_file()}
    sync()
    assert {p: p.stat().st_mtime_ns for p in host.rglob("*") if p.is_file()} == before

    # the plugin is gone; the `Info.plist` of the app wins
    plugins = []
    own = {"CFBundleDisplayName": "Mine", "UIBackgroundModes": ["audio"]}
    (host / "App" / "Info.plist").write_bytes(plistlib.dumps(own))
    sync()
    info = plistlib.loads((host / ".pytauri" / "Info.plist").read_bytes())
    assert info["CFBundleDisplayName"] == "Mine"
    assert "NSCameraUsageDescription" not in info
    assert not list(swift.rglob("P.swift"))


def test_the_table_of_a_plugin_changes_what_ios_says(tmp_path: Path) -> None:
    _swift(
        tmp_path, "gps", 'enabled-by = "location"\n[info]\nNSXUsageDescription = "a"\n'
    )
    _swift(
        tmp_path,
        "bg",
        'enabled-by = "background"\n[info]\nUIBackgroundModes = ["fetch"]\n',
    )
    assert ios.find_native(tmp_path, {}) == []
    tables = {
        "location": {"reason": "To guide you."},
        "background": {"service_type": "location"},
    }
    bg, gps = ios.find_native(tmp_path, {"plugins": tables})
    assert gps.info == {"NSXUsageDescription": "To guide you."}
    assert bg.info == {"UIBackgroundModes": ["fetch", "location"]}


@pytest.mark.parametrize(
    "extra", ['class = "a-b"', 'name = "A"', "x = 1", 'name = "a\\"b"']
)
def test_a_wrong_plugin_is_refused(tmp_path: Path, extra: str) -> None:
    directory = tmp_path / "p" / "ios"
    directory.mkdir(parents=True)
    keys = {"name": '"p"', "class": '"P"'} | dict([extra.split(" = ", 1)])
    text = "".join(f"{k} = {v}\n" for k, v in keys.items())
    (directory / "plugin.toml").write_text(text, "utf-8")
    (directory / "P.swift").write_text("", "utf-8")
    with pytest.raises(IosError, match=r"plugin\.toml"):
        ios.find_native(tmp_path, {})


def test_the_new_plugin_has_a_side_in_swift(tmp_path: Path) -> None:
    dest = new_plugin("my-tools", tmp_path / "out", mobile=True)
    (found,) = ios.find_native(dest, {})
    assert (found.name, found.class_name) == ("my-tools", "MyToolsPlugin")


def test_native_modules_become_frameworks(tmp_path: Path) -> None:
    root = tmp_path / "python"
    lib = root / "lib" / "python3.14"
    names = {
        lib / "lib-dynload" / "_json.cpython-314-iphoneos.so": "_json",
        lib / "site-packages" / "a_b" / "_c.abi3.so": "a_b._c",
    }
    for path in names:
        path.parent.mkdir(parents=True)
        path.write_bytes(b"code")
    out = tmp_path / "Frameworks"
    _ios_python.frameworks(root, out, "com.example.app", SLICES["device"])
    for path, name in names.items():
        assert not path.exists()
        framework = out / f"{name}.framework"
        assert (framework / name).read_bytes() == b"code"
        # `importlib` follows one, and the other is the way back
        link = path.with_suffix(".fwork")
        assert link.read_text("utf-8") == f"Frameworks/{name}.framework/{name}\n"
        origin = (framework / f"{name}.origin").read_text("utf-8").strip()
        assert tmp_path / origin == link
        info = plistlib.loads((framework / "Info.plist").read_bytes())
        assert info["CFBundleSupportedPlatforms"] == ["iPhoneOS"]
        assert "_" not in info["CFBundleIdentifier"]


def test_an_iphone_only_loads_the_native_code_of_the_app() -> None:
    assert SLICES["simulator"].loads("numpy/_core.so")
    assert not SLICES["device"].loads("numpy/_core.so")
    assert SLICES["device"].loads("humanize/__init__.py")


@pytest.mark.parametrize("text", ["x = 1", 'orientation = "up"'])
def test_wrong_settings_are_refused(tmp_path: Path, text: str) -> None:
    _app(tmp_path, settings=text)
    with pytest.raises(IosError, match=r"tool\.pytauri-next\.ios"):
        _ios_python.settings(tmp_path)


def test_the_team_must_be_chosen(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("PYTAURI_IOS_TEAM", raising=False)
    monkeypatch.setattr(ios, "teams", lambda: {"A" * 10: "Me"})
    assert ios.need_team(Settings()) == "A" * 10
    monkeypatch.setattr(ios, "teams", lambda: {"A" * 10: "Me", "B" * 10: "Work"})
    with pytest.raises(IosError, match='team = "BBBBBBBBBB"  # Work'):
        ios.need_team(Settings())
    assert ios.need_team(Settings(team="B" * 10)) == "B" * 10
    monkeypatch.setattr(ios, "teams", dict)
    with pytest.raises(IosError, match="Apple ID"):
        ios.need_team(Settings())


@pytest.mark.skipif(
    sys.platform != "darwin" or shutil.which("xcodebuild") is None, reason="Xcode"
)
def test_xcode_reads_the_project(tmp_path: Path) -> None:
    host = ios.sync_host(tmp_path, _app(tmp_path), plugins=[])
    result = subprocess.run(
        ["xcodebuild", "-list", "-project", str(host / "App.xcodeproj")],
        capture_output=True,
        text=True,
        check=False,
    )
    assert "Schemes:\n        App" in result.stdout, result.stderr


def test_an_iphone_reaches_the_server_of_the_mac() -> None:
    class Page(http.server.BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"page")

        def log_message(self, *_: object) -> None:
            pass

    server = http.server.HTTPServer(("127.0.0.1", 0), Page)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = _lan.share_url(f"http://localhost:{server.server_port}/")
    assert "localhost" not in url
    port = url.rpartition(":")[2]  # by this address: a firewall may stop the other
    with urllib.request.urlopen(f"http://127.0.0.1:{port}") as page:
        assert page.read() == b"page"
    server.shutdown()
