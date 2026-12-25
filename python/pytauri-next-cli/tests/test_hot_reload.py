"""Hot reload: what runs again, what keeps its value, what reaches the other modules."""

import importlib
import sys
import textwrap
from collections import UserDict, namedtuple
from collections.abc import Iterator
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest
from pytauri_next_cli._hot_reload import Reloader, Result

Command = namedtuple("Command", "handler")


class Commands(UserDict[str, Any]):
    """Like `pytauri.ipc.Commands`."""

    def __init__(self) -> None:
        super().__init__()
        self._experimental_gen_ts: dict[str, Any] = {}

    def command(self, function: Any) -> Any:
        if function.__name__ in self:
            raise ValueError("already exists")
        self[function.__name__] = Command(function)
        self._experimental_gen_ts[function.__name__] = function
        return function


class Plugin:
    """Like `pytauri_utils.plugin.Plugin`."""

    def __init__(self) -> None:
        self.commands = Commands()

    def install(self, commands: Commands) -> None:
        if commands.keys() & self.commands.keys():
            raise ValueError("already registered")
        commands.update(self.commands)


class App:
    """A package `hr_app` on the disk, imported, and its reloader."""

    def __init__(self, root: Path) -> None:
        self.root = root / "hr_app"
        self.root.mkdir()
        self.reloader = Reloader((Commands,))

    def write(self, name: str, code: str) -> Path:
        path = self.root / name
        path.write_text(textwrap.dedent(code), "utf-8")
        return path

    def start(self, **files: str) -> None:
        for name, code in {"__init__": "", **files}.items():
            self.write(f"{name}.py", code)
        for name in files:
            importlib.import_module(f"hr_app.{name}")
        self.reloader.remember(["hr_app"])

    def edit(self, name: str, old: str, new: str) -> Result:
        path = self.root / f"{name}.py"
        text = path.read_text("utf-8")
        assert old in text
        path.write_text(text.replace(old, new), "utf-8")
        return self.reloader.reload([path])

    def __getattr__(self, name: str) -> ModuleType:
        return sys.modules[f"hr_app.{name}"]


@pytest.fixture
def app(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[App]:
    monkeypatch.syspath_prepend(str(tmp_path))
    monkeypatch.setattr(sys, "dont_write_bytecode", True)
    yield App(tmp_path)
    for name in [n for n in sys.modules if n.partition(".")[0] == "hr_app"]:
        del sys.modules[name]


SHOP = """
from test_hot_reload import Commands
from hr_app.services import Item, price as cost
from hr_app import services

commands = Commands()
state = []


@commands.command
def total(body: Item) -> int:
    return cost()


@commands.command
def other() -> int:
    return services.price()
"""
SERVICES = """
cache = {}
opened = []
opened.append(object())


class Item:
    size = 1


def price() -> int:
    return 1
"""


def test_a_change_reaches_the_modules_that_import_it(app: App) -> None:
    app.start(services=SERVICES, shop=SHOP)
    state, item, cache = app.shop.state, app.shop.Item, app.services.cache
    state.append("kept")
    total = app.shop.commands["total"].handler
    result = app.edit("services", "return 1", "return 2")
    assert result.modules == ["hr_app.services", "hr_app.shop"]
    assert app.shop.commands["total"].handler(None) == 2
    assert app.shop.commands["other"].handler() == 2
    # nothing else ran again
    assert app.shop.commands["total"].handler is total
    assert app.shop.state is state
    assert app.shop.Item is item
    assert app.services.cache is cache
    assert len(app.services.opened) == 1


def test_a_changed_model_registers_the_commands_that_use_it_again(app: App) -> None:
    app.start(services=SERVICES, shop=SHOP)
    commands, other = app.shop.commands, app.shop.commands["other"]
    app.edit("services", "size = 1", "size = 5")
    handler = commands["total"].handler
    assert handler.__annotations__["body"].size == 5
    assert app.shop.commands is commands  # the app holds this one
    assert commands["other"] is other
    assert commands._experimental_gen_ts.keys() == {"total", "other"}


def test_a_chain_of_imports(app: App) -> None:
    app.start(
        base="RATE = 2\n",
        middle="from .base import RATE\n\n\ndef double(x=RATE):\n    return x\n",
        top="from hr_app.middle import double\n\nRESULT = double()\nKEPT = object()\n",
    )
    kept = app.top.KEPT
    app.edit("base", "2", "3")
    assert app.top.RESULT == 3
    assert app.top.KEPT is kept


def test_commands_renamed_and_removed(app: App) -> None:
    app.start(services=SERVICES, shop=SHOP)
    app.edit("shop", "def other", "def renamed")
    assert app.shop.commands.keys() == {"total", "renamed"}
    assert not hasattr(app.shop, "other")


def test_commands_in_a_registry_of_another_module(app: App) -> None:
    app.start(
        registry="from test_hot_reload import Commands\ncommands = Commands()\n",
        api='from hr_app.registry import commands\n\n\n@commands.command\ndef greet():\n    return "v1"\n',
    )
    app.edit("api", "v1", "v2")
    assert app.registry.commands["greet"].handler() == "v2"


@pytest.mark.parametrize("change", ["return 1", "class Kv"])
def test_a_plugin_installed_in_the_app(app: App, change: str) -> None:
    app.start(
        plug="""
        from test_hot_reload import Plugin

        class Kv(Plugin):
            pass

        kv = Kv()

        @kv.commands.command
        def get():
            return 1
        """,
        main="""
        from test_hot_reload import Commands
        from hr_app.plug import kv

        commands = Commands()
        kv.install(commands)
        """,
    )
    new = "return 2" if change == "return 1" else "x = 1\n\n\nclass Kv"
    app.edit("plug", change, new)
    if change == "class Kv":  # only a new line: the class itself is the same
        app.edit("plug", "    pass", "    y = 1")
        app.edit("plug", "return 1", "return 2")
    assert app.main.commands["get"].handler() == 2


@pytest.mark.parametrize("bad", ["1 / 0", "def (", "import not_a_module"])
def test_an_error_changes_nothing(app: App, bad: str) -> None:
    app.start(services=SERVICES, shop=SHOP)
    path = app.root / "services.py"
    good = path.read_text("utf-8")
    path.write_text(good.replace("return 1", "return 2") + f"\n{bad}\n", "utf-8")
    with pytest.raises((ZeroDivisionError, SyntaxError, ImportError)):
        app.reloader.reload([path])
    assert app.shop.commands["total"].handler(None) == 1
    assert app.services.price() == 1
    path.write_text(good.replace("return 1", "return 3"), "utf-8")  # fixed
    app.reloader.reload([path])
    assert app.shop.commands["total"].handler(None) == 3


def test_an_error_in_a_module_that_imports_it_changes_nothing(app: App) -> None:
    app.start(
        a="def f():\n    return 1\n",
        b="from hr_app.a import f\n\nX = 1 / f()\n",
    )
    with pytest.raises(ZeroDivisionError):
        app.edit("a", "return 1", "return 0")
    assert (app.a.f(), app.b.f(), app.b.X) == (1, 1, 1)


def test_comments_and_moved_lines(app: App) -> None:
    app.start(services=SERVICES)
    price = app.services.price
    line = price.__code__.co_firstlineno
    result = app.edit("services", "cache = {}", "# a comment\n\n\ncache = {}")
    assert result.modules == []
    assert app.services.price is price
    assert price.__code__.co_firstlineno == line + 3  # tracebacks show the right line


def test_a_name_that_is_gone(app: App) -> None:
    app.start(
        a="def f():\n    return 1\n",
        b="from hr_app.a import f\n\n\ndef g():\n    f()\n",
    )
    result = app.edit("a", "def f", "def h")
    assert result.warnings == [
        "hr_app.b imports `f`, which hr_app.a no longer has",
    ]


def test_two_modules_that_import_each_other(app: App) -> None:
    app.start(
        a="def f():\n    from hr_app.b import g\n    return g()\n",
        b="from hr_app import a\n\n\ndef g():\n    return 1\n",
    )
    app.edit("b", "return 1", "return 2")
    assert app.a.f() == 2


def test_the_hook_and_the_replaced_functions(app: App) -> None:
    app.start(
        a="""
        engine = "v1"
        closed = []

        async def ticker():
            return 1

        def __hot_reload__(previous):
            if previous["engine"] != engine:
                closed.append(previous["engine"])
        """
    )
    old = app.a.ticker
    result = app.edit("a", "return 1", "return 2")
    assert result.replaced == {old: app.a.ticker}
    assert app.a.closed == []
    app.edit("a", '"v1"', '"v2"')
    assert app.a.closed == ["v1"]


def test_a_new_module_then_edited(app: App) -> None:
    app.start(a="X = 1\n")
    app.write("new.py", "def f():\n    return 1\n")
    app.edit("a", "X = 1", "from hr_app.new import f\nX = f()")
    assert app.a.X == 1
    app.edit("new", "return 1", "return 2")
    assert app.a.X == 2


def test_a_module_imported_later_by_a_function(app: App) -> None:
    app.start(a="def f():\n    from hr_app.late import X\n    return X\n")
    app.reloader.reload(
        [app.write("late.py", "X = 1\n")]
    )  # a new file, as the watcher sends it
    assert app.a.f() == 1
    app.edit("late", "1", "2")
    assert app.a.f() == 2


def test_the_functions_that_are_gone(app: App) -> None:
    app.start(a="def f():\n    pass\n\n\ndef g():\n    pass\n")
    f = app.a.f
    assert app.edit("a", "def f():\n    pass\n", "").removed == [f]
