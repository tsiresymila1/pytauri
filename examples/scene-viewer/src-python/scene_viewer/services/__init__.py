"""Business code, plain Python: no pytauri import, tested directly."""

import sys
from importlib.util import find_spec
from pathlib import Path
from types import ModuleType


def _leave_the_app_as_it_is() -> None:
    """`ifcopenshell.express` writes a parser in its own folder when it does not find its
    source, and a built app has none: its signature would then be broken. We only need the
    rules that are beside it, so this package comes without what it does when it starts."""
    found = find_spec("ifcopenshell")
    if found is None or not found.submodule_search_locations:
        return
    folder = Path(found.submodule_search_locations[0], "express")
    if not (folder / "express_parser.py").exists():
        package = ModuleType("ifcopenshell.express")
        package.__path__ = [str(folder)]
        sys.modules.setdefault("ifcopenshell.express", package)


_leave_the_app_as_it_is()
