"""Designs: kept beside the IFC files that are made from them, and changed piece by piece."""

import json
import re
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from scene_viewer.errors import SceneError
from scene_viewer.services import maker
from scene_viewer.services.design import Design


class Workshop:
    def __init__(self, folder: Path) -> None:
        self.folder = folder

    def make(self, content: dict[str, Any]) -> Path:
        """The IFC file of this design. The same name gives the same file: what was added
        around the building stays when it is made again."""
        try:
            design = Design.model_validate(content)
        except ValidationError as e:
            raise SceneError(_readable(e)) from None
        safe = re.sub(r"[^\w .-]+", "_", design.name).strip(" .") or "Building"
        file = maker.make(design, self.folder / f"{safe}.ifc")
        kept = design.model_dump(mode="json", exclude_unset=True)
        file.with_suffix(".json").write_text(json.dumps(kept, indent=1), "utf-8")
        return file

    def read(self, source: str) -> dict[str, Any]:
        """The design of the building that is open."""
        file = Path(source).with_suffix(".json")
        if Path(source).parent != self.folder or not file.exists():
            raise SceneError(
                "this building was not made here: it has no design to change"
            )
        return json.loads(file.read_text("utf-8"))

    def change(self, source: str, changes: list[dict[str, Any]]) -> Path:
        """`changes`: {"path": "storeys/0/walls/2/end", "value": [4, 2]}. No value: it is
        taken away. "-" at the end of a path: added to the list."""
        design = self.read(source)
        for change in changes:
            _apply(design, str(change["path"]), change)
        return self.make(design)


def _apply(design: Any, path: str, change: dict[str, Any]) -> None:
    *way, last = path.strip("/").split("/")
    here = design
    try:
        for step in way:
            if isinstance(here, dict) and step not in here:
                here[step] = [] if last == "-" and step == way[-1] else {}
            here = here[int(step)] if isinstance(here, list) else here[step]
        key: Any = last
        if isinstance(here, list) and last != "-":
            key = int(last)
        if "value" not in change:
            del here[key]
        elif key == "-":
            here.append(change["value"])
        else:
            here[key] = change["value"]
    except (KeyError, IndexError, ValueError, TypeError, AttributeError):
        raise SceneError(f"there is nothing at {path!r} in this design") from None


def _readable(e: ValidationError) -> str:
    said = [f"{'/'.join(map(str, x['loc']))}: {x['msg']}" for x in e.errors()[:8]]
    return "this design is not right:\n" + "\n".join(said)
