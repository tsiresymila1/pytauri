"""Hot reload: run what changed in a module, and what depends on it. Not a public API.

`importlib.reload` runs a whole module again: its state is lost (connections, caches), and
the modules that did `from services import price` keep the old `price`. Here:

- the new source is compared with the previous one, statement by statement. Only those that
  changed run again, and those that used at module level (a decorator, an annotation, a base
  class, `X = f()`) a name that changed. The others keep their value: that is the state;
- then the modules that import the changed names get the new ones, by the same rules;
- if anything fails, every module is put back as it was: the app goes on with its code.

What is running is not replaced: a coroutine ends with the code it started with.
"""

from __future__ import annotations

import ast
import importlib
import importlib.util
import sys
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field
from pathlib import Path
from types import CodeType, FunctionType, ModuleType
from typing import Any, Union

__all__ = ["Reloader", "Result"]

_Function = Union[ast.FunctionDef, ast.AsyncFunctionDef]
_ROUNDS = 5
"""Modules importing each other could send changes back and forth."""


@dataclass
class Result:
    """What a reload did."""

    modules: list[str] = field(default_factory=list)
    """The modules with new code, in order."""
    replaced: dict[Any, Any] = field(default_factory=dict)
    """Functions: old -> new. The caller may restart those that run."""
    removed: list[Any] = field(default_factory=list)
    """Functions that the new code no longer has."""
    warnings: list[str] = field(default_factory=list)


class _Names(ast.NodeVisitor):
    """The names that a statement binds, and those it reads when it runs."""

    def __init__(self) -> None:
        self.bound: set[str] = set()
        self.used: set[str] = set()
        self.later: set[str] = set()
        """Read by the bodies of functions: only when they are called."""

    def visit_Name(self, node: ast.Name) -> None:
        (self.used if isinstance(node.ctx, ast.Load) else self.bound).add(node.id)

    def visit_AugAssign(self, node: ast.AugAssign) -> None:
        self.generic_visit(node)
        if isinstance(node.target, ast.Name):  # `x += 1` reads it too
            self.used.add(node.target.id)

    def _function(self, node: _Function | ast.Lambda) -> None:
        if not isinstance(node, ast.Lambda):
            self.bound.add(node.name)
            for decorator in node.decorator_list:
                self.visit(decorator)
            if node.returns is not None:
                self.visit(node.returns)
        self.visit(node.args)  # annotations and default values
        inner = _Names()
        body = [node.body] if isinstance(node, ast.Lambda) else node.body
        for child in body:
            inner.visit(child)
        self.later |= inner.used | inner.later

    visit_FunctionDef = _function  # noqa: N815
    visit_AsyncFunctionDef = _function  # noqa: N815
    visit_Lambda = _function  # noqa: N815

    def visit_ClassDef(self, node: ast.ClassDef) -> None:
        for child in (*node.decorator_list, *node.bases, *node.keywords):
            self.visit(child)
        inner = _Names()
        for child in node.body:
            inner.visit(child)
        # the attributes of the class are not names of the module
        self.used |= inner.used - inner.bound
        self.later |= inner.later
        self.bound.add(node.name)

    def _import(self, node: ast.Import | ast.ImportFrom) -> None:
        for alias in node.names:
            self.bound.add(alias.asname or alias.name.partition(".")[0])

    visit_Import = _import  # noqa: N815
    visit_ImportFrom = _import  # noqa: N815

    def visit_arg(self, node: ast.arg) -> None:
        if node.annotation is not None:
            self.visit(node.annotation)

    def visit_Constant(self, node: ast.Constant) -> None:
        # an annotation in quotes, or anything else in quotes: at worst one more run
        if isinstance(node.value, str) and node.value.isidentifier():
            self.used.add(node.value)


def _names(statement: ast.stmt) -> _Names:
    names = _Names()
    names.visit(statement)
    return names


def _is_import(statement: ast.stmt) -> bool:
    return isinstance(statement, (ast.Import, ast.ImportFrom))


def _is_future(statement: ast.stmt) -> bool:
    return isinstance(statement, ast.ImportFrom) and statement.module == "__future__"


def _imported(  # noqa: C901
    module: ModuleType, tree: ast.Module
) -> Iterator[tuple[str, str, str]]:
    """`(module, name, name here)` for each `from module import name` at module level.

    `name` is empty for `import module` and for `*`.
    """

    def walk(statements: list[ast.stmt]) -> Iterator[ast.stmt]:
        for statement in statements:
            yield statement
            if isinstance(statement, (ast.If, ast.Try)):
                for part in ("body", "orelse", "finalbody"):
                    yield from walk(getattr(statement, part, []))

    package = getattr(module, "__package__", "") or ""
    for node in walk(tree.body):
        if isinstance(node, ast.Import):
            for alias in node.names:
                yield alias.name, "", alias.asname or alias.name.partition(".")[0]
        elif isinstance(node, ast.ImportFrom):
            name = node.module or ""
            if node.level:
                try:
                    name = importlib.util.resolve_name("." * node.level + name, package)
                except ImportError:
                    continue
            for alias in node.names:
                yield (
                    name,
                    "" if alias.name == "*" else alias.name,
                    (alias.asname or alias.name),
                )


def _codes(code: CodeType, prefix: str = "") -> Iterator[tuple[str, CodeType]]:
    """The functions of a compiled module: `(qualified name, code)`."""
    for const in code.co_consts:
        if isinstance(const, CodeType):
            name = f"{prefix}{const.co_name}"
            yield name, const
            yield from _codes(const, f"{name}.")


def _functions(module: ModuleType) -> Iterator[FunctionType]:  # noqa: C901
    """The functions and methods defined in `module`, under their decorators."""
    seen: set[int] = set()

    def walk(value: Any) -> Iterator[FunctionType]:
        if id(value) in seen:
            return
        seen.add(id(value))
        if isinstance(value, (staticmethod, classmethod)):
            value = value.__func__
        elif isinstance(value, property):
            for part in (value.fget, value.fset, value.fdel):
                yield from walk(part)
            return
        if isinstance(value, FunctionType):
            if value.__module__ == module.__name__:
                yield value
            yield from walk(getattr(value, "__wrapped__", None))
        elif isinstance(value, type) and value.__module__ == module.__name__:
            for member in list(vars(value).values()):
                yield from walk(member)

    for value in list(vars(module).values()):
        yield from walk(value)


class Reloader:
    """Reloads the modules of an app, whose sources it knows since they were loaded."""

    def __init__(self, live_types: tuple[type[Any], ...] = ()) -> None:
        """`live_types`: the registries of commands (`pytauri.ipc.Commands`)."""
        self.live_types = live_types
        self.sources: dict[str, str] = {}

    def remember(self, roots: Iterable[str]) -> None:
        """Read the sources of the loaded modules of the packages `roots`."""
        wanted = set(roots)
        for name, module in list(sys.modules.items()):
            if name.partition(".")[0] in wanted and name not in self.sources:
                source = self._read(module)
                if source is not None:
                    self.sources[name] = source

    @staticmethod
    def _read(module: ModuleType) -> str | None:
        file = getattr(module, "__file__", None)
        if not file or not file.endswith(".py"):
            return None
        try:
            return Path(file).read_text("utf-8")
        except (OSError, UnicodeDecodeError):
            return None

    def reload(self, paths: Iterable[Path]) -> Result:
        """Bring the modules of the files `paths` up to date; raises if their code fails."""
        importlib.invalidate_caches()  # a package that was just installed
        wanted = {p.resolve() for p in paths}
        changed = [
            module
            for module in list(sys.modules.values())
            if (file := getattr(module, "__file__", None))
            and Path(file).resolve() in wanted
        ]
        roots = {m.__name__.partition(".")[0] for m in changed}
        new = {m.__name__: self._read(m) for m in changed}
        for name in new.keys() - self.sources.keys():
            self.sources[name] = ""  # imported since the last time: run all of it
        self.remember(roots)
        run = _Run(self, roots)
        try:
            for module in changed:
                source = new[module.__name__]
                if source is not None:
                    run.update(module, source)
            run.propagate()
        except BaseException:
            run.undo()
            raise
        run.finish()
        for name, source in new.items():
            if source is not None:
                self.sources[name] = source
        self.remember(roots)  # what the new code imported
        return run.result


class _Run:
    """One reload."""

    def __init__(self, reloader: Reloader, roots: set[str]) -> None:
        self.reloader = reloader
        self.result = Result()
        self.modules = [
            module
            for name, module in list(sys.modules.items())
            if name.partition(".")[0] in roots and name in reloader.sources
        ]
        self.registries = self._find_registries()
        self.before = {m.__name__: dict(vars(m)) for m in self.modules}
        self.registered = [
            (r, dict(r.data), dict(getattr(r, "_experimental_gen_ts", None) or {}))
            for r in self.registries
        ]
        self.pending: dict[str, set[str]] = {}
        """Module -> its names that changed, not sent yet to those that import them."""

    def _find_registries(self) -> list[Any]:
        """The `Commands` of the app, also those of its plugins (`plugin.commands`)."""
        types = self.reloader.live_types
        found: dict[int, Any] = {}
        for module in self.modules if types else []:
            for value in list(vars(module).values()):
                for candidate in (value, getattr(value, "commands", None)):
                    if isinstance(candidate, types):
                        found[id(candidate)] = candidate
        return list(found.values())

    # --- one module

    def update(self, module: ModuleType, source: str) -> None:
        """Run the statements of `source` that are not in the previous one."""
        name = module.__name__
        old = self.reloader.sources.get(name)
        file = str(module.__file__)
        tree = ast.parse(source, file)
        if old == source:
            return
        previous = [ast.dump(s) for s in ast.parse(old or "").body]
        left = list(previous)
        changed: set[int] = set()
        for i, statement in enumerate(tree.body):
            dump = ast.dump(statement)
            if dump in left:
                left.remove(dump)
            else:
                changed.add(i)
        gone: set[str] = set()
        for statement in ast.parse(old or "").body:
            if ast.dump(statement) in left:
                gone |= _names(statement).bound
        still = {n for s in tree.body for n in _names(s).bound}
        self.run(module, tree, changed, names=set(), removed=gone - still)
        self._move_lines(module, compile(source, file, "exec", dont_inherit=True))

    def run(  # noqa: C901
        self,
        module: ModuleType,
        tree: ast.Module,
        changed: set[int],
        names: set[str],
        removed: set[str] | None = None,
        used: set[str] | None = None,
    ) -> None:
        """Run the statements `changed` of a module, and those that need them or `names`.

        `used`: modules it imports, whose content changed.
        """
        infos = [_names(s) for s in tree.body]
        bodies: dict[str, set[str]] = {}  # what a function reads, when it is called
        for info in infos:
            for bound in info.bound:
                bodies.setdefault(bound, set()).update(info.later)

        def reads(i: int) -> set[str]:
            info = infos[i]
            if isinstance(tree.body[i], (ast.FunctionDef, ast.AsyncFunctionDef)):
                return info.used
            seen = set(info.used)  # `X = f()` calls f, and what f calls
            todo = list(seen)
            while todo:
                for name in bodies.get(todo.pop(), set()) - seen:
                    seen.add(name)
                    todo.append(name)
            return seen

        dirty = names | (removed or set()) | (used or set())
        todo = set(changed)
        for i in changed:
            dirty |= infos[i].bound
        while True:
            more = {
                i
                for i, statement in enumerate(tree.body)
                if i not in todo and not _is_import(statement) and reads(i) & dirty
            }
            if not more:
                break
            todo |= more
            for i in more:
                dirty |= infos[i].bound
        namespace = vars(module)
        before = dict(namespace)
        self._unregister(module, dirty)
        for name in removed or ():
            namespace.pop(name, None)
        body = [s for i, s in enumerate(tree.body) if i in todo or _is_future(s)]
        code = compile(
            ast.Module(body=body, type_ignores=[]),
            str(module.__file__),
            "exec",
            dont_inherit=True,
        )
        if todo:
            exec(code, namespace)
        for name in dirty:  # the app holds this very registry: refill it
            old, new = before.get(name), namespace.get(name)
            types = self.reloader.live_types
            if old is not new and isinstance(old, types) and isinstance(new, types):
                old.data = dict(new.data)
                old._experimental_gen_ts = new._experimental_gen_ts
                namespace[name] = old
        if (todo or names or removed) and module.__name__ not in self.result.modules:
            self.result.modules.append(module.__name__)
        self.pending.setdefault(module.__name__, set()).update(dirty - (used or set()))

    def _unregister(self, module: ModuleType, names: set[str]) -> None:
        """Forget the commands of `names`, functions or plugins: they are registered again."""

        def forget(registry: Any, key: Any) -> None:
            del registry.data[key]
            recorded = getattr(registry, "_experimental_gen_ts", None)
            if recorded is not None:
                recorded.pop(key, None)

        plugins = [getattr(vars(module).get(n), "commands", None) for n in names]
        installed = {
            id(command)
            for plugin in plugins
            if isinstance(plugin, self.reloader.live_types)
            for command in plugin.data.values()
        }
        for registry in self.registries:
            own = any(registry is plugin for plugin in plugins)
            for key, command in list(registry.data.items()):
                handler = getattr(command, "handler", None)
                if (
                    getattr(handler, "__module__", None) == module.__name__
                    and getattr(handler, "__qualname__", "") in names
                ) or (id(command) in installed and not own):
                    forget(registry, key)

    @staticmethod
    def _move_lines(module: ModuleType, code: CodeType) -> None:
        """Functions that did not change may have moved: tracebacks and breakpoints follow."""
        codes = dict(_codes(code))
        for function in _functions(module):
            new = codes.get(function.__qualname__.replace("<locals>.", ""))
            old = function.__code__
            if (
                new is not None
                and new.co_firstlineno != old.co_firstlineno
                and new.co_code == old.co_code
                and new.co_freevars == old.co_freevars
            ):
                function.__code__ = new

    # --- the modules that import it

    def propagate(self) -> None:
        """Give the changed names to the modules that import them, and so on."""
        for _ in range(_ROUNDS):
            pending, self.pending = self.pending, {}
            pending = {m: n for m, n in pending.items() if n}
            if not pending:
                return
            for module in self.modules:
                source = self.reloader.sources[module.__name__]
                if module.__name__ in self.result.modules:
                    source = self.reloader._read(module) or source  # pyright: ignore[reportPrivateUsage]
                self._receive(module, source, pending)

    def _receive(
        self, module: ModuleType, source: str, pending: dict[str, set[str]]
    ) -> None:
        tree = ast.parse(source, str(module.__file__))
        namespace = vars(module)
        received: set[str] = set()
        used: set[str] = set()
        for origin, name, here in _imported(module, tree):
            names = pending.get(origin)
            if not names or origin == module.__name__:
                continue
            target = sys.modules[origin]
            if name:
                wanted = {name: here} if name in names else {}
            elif here == "*":
                wanted = {n: n for n in names if not n.startswith("_")}
            else:  # `import services`: `services.price` is new already, but used where?
                used.add(here)
                continue
            for there, local in wanted.items():
                if not hasattr(target, there):
                    if name:
                        self.result.warnings.append(
                            f"{module.__name__} imports `{there}`, "
                            f"which {origin} no longer has"
                        )
                    continue
                value = getattr(target, there)
                if namespace.get(local) is not value:
                    namespace[local] = value
                    received.add(local)
        if received or used:
            self.run(module, tree, set(), received, used=used)

    # --- the end

    def undo(self) -> None:
        """Put the modules and the commands back as they were."""
        for module in self.modules:
            namespace = vars(module)
            before = self.before[module.__name__]
            for name in set(namespace) - set(before):
                del namespace[name]
            namespace.update(before)
        for registry, data, recorded in self.registered:
            registry.data.clear()
            registry.data.update(data)
            types = getattr(registry, "_experimental_gen_ts", None)
            if types is not None:
                types.clear()
                types.update(recorded)

    def finish(self) -> None:
        """Copy the new commands where the old ones were installed; note what is replaced."""
        latest = {
            key: value
            for registry, data, _ in self.registered
            for key, value in registry.data.items()
            if data.get(key) is not value
        }
        for registry, data, _ in self.registered:
            for key in data.keys() & latest.keys():
                registry.data[key] = latest[key]
        for name in self.result.modules:
            before = self.before[name]
            for key, value in vars(sys.modules[name]).items():
                old = before.get(key)
                if (
                    isinstance(old, FunctionType)
                    and isinstance(value, FunctionType)
                    and old is not value
                ):
                    self.result.replaced[old] = value
            self.result.removed += [
                old
                for key, old in before.items()
                if isinstance(old, FunctionType)
                and old.__module__ == name
                and key not in vars(sys.modules[name])
            ]
            hook = vars(sys.modules[name]).get("__hot_reload__")
            if callable(hook):
                try:
                    hook(before)
                except Exception as e:
                    self.result.warnings.append(f"{name}.__hot_reload__ failed: {e!r}")
