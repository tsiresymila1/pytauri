"""The MCP server: what an AI agent can ask to Scene Viewer.

Started by the agent, for example: `claude mcp add scene-viewer -- uv run scene-viewer-mcp`.
"""

import base64
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field

try:
    from mcp.server.mcpserver import Image, MCPServer
    from mcp.server.mcpserver.exceptions import ToolError
except ImportError:
    raise SystemExit("the MCP server is an extra: uv sync --extra agent") from None

from scene_viewer.agent.link import AppError, Link
from scene_viewer.services.design import Design

Point = Annotated[
    tuple[float, float, float],
    Field(description="metres: x to the east, y to the north, z up"),
]
Place = Annotated[
    tuple[float, float] | Point,
    Field(description="metres; without z it stands on what is there"),
]
AFTER = "southeast"  # the view of the picture that comes with a building

server = MCPServer(
    "scene-viewer",
    instructions=(
        "Scene Viewer is a desktop app for architects, on the user's screen. Make a building "
        "with `make_building`, look at the picture that comes back, and correct it with "
        "`change_building`. Then furnish it, light it, and save photos, films or a PDF. "
        "Always look with `picture` before you say that something is done. Metres everywhere: "
        "x to the east, y to the north, z up."
    ),
)
_link = Link()


def ask(tool: str, **arguments: Any) -> Any:
    try:
        return _link.ask(tool, **arguments)
    except AppError as e:
        raise ToolError(str(e)) from None  # the agent reads it, and corrects


class Thing(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: str = Field(
        description="from `library`: tree, sofa, car, lamp:bulb, shape:box..."
    )
    at: Place
    turn: float = Field(
        default=0, description="degrees, counter-clockwise; at 0 it faces south"
    )
    size: float | tuple[float, float, float] = Field(
        default=1,
        description="times its size; width, depth, height. Shapes are 1 m wide",
    )
    finish: str | None = Field(
        default=None, description="of a shape: a finish, or paint#rrggbb"
    )
    way: list[Place] = Field(
        default=[], description="where a person or a car goes, by itself"
    )
    power: float | None = Field(
        default=None, description="of a lamp; 1 is a usual bulb"
    )
    warmth: float | None = Field(default=None, description="of a lamp, in kelvin")


class Change(BaseModel):
    model_config = ConfigDict(extra="forbid")
    path: str = Field(
        description='"storeys/0/walls/2/end", or "storeys/0/walls/-" to add one'
    )
    value: Any = Field(default=None, description="leave it out to take the thing away")


class View(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)
    from_: Point = Field(alias="from", description="where the camera is")
    to: Point = Field(description="what it looks at")
    hour: float | None = None
    seconds: float = Field(default=4, description="until the next view")


def _picture(width: int = 1280, height: int = 800) -> Image:
    said = ask("picture", width=width, height=height)
    return Image(data=base64.b64decode(said["jpeg"]), format="jpeg")


def _shown(said: Any) -> list[Any]:
    ask("look", view=AFTER)
    return [f"Made: {said}. Seen from the {AFTER}:", _picture()]


@server.tool(structured_output=False)
def make_building(design: Design) -> list[Any]:
    """Make a building from a complete description, show it in the app and return a picture.

    The same name makes the same building again: what was added around it stays. The result
    is a real IFC file. Give `footprint` counter-clockwise from the south-west corner, so
    that side 0 is the south wall. Walls, slabs, joints, elevations and stair holes are
    worked out.
    """
    content = design.model_dump(mode="json", exclude_unset=True)
    return _shown(ask("make_building", design=content))


@server.tool(structured_output=False)
def change_building(changes: list[Change]) -> list[Any]:
    """Change parts of the design of the building that was made here, and make it again.
    Paths are those of `read_design`. Returns a picture."""
    sent = [c.model_dump(mode="json", exclude_unset=True) for c in changes]
    return _shown(ask("change_building", changes=sent))


@server.tool()
def read_design() -> dict[str, Any]:
    """The description of the building that is open, when it was made here."""
    return ask("read_design")


@server.tool()
def describe() -> dict[str, Any]:
    """What is open: storeys, rooms and their areas, how many elements of each kind, the
    box around the building, the sky."""
    return ask("describe")


@server.tool()
def elements(
    kind: str | None = None, storey: str | None = None, name: str | None = None
) -> list[dict[str, Any]]:
    """The elements of the building: guid, name, kind, material, area, volume, place, size.
    Each word filters, wherever it is in the text."""
    return ask("elements", kind=kind, storey=storey, name=name)


@server.tool()
def library() -> dict[str, Any]:
    """The objects that can be added, the finishes, the kinds of weather, the views."""
    return ask("library")


@server.tool(structured_output=False)
def picture(
    view: Literal[
        "south",
        "north",
        "east",
        "west",
        "southeast",
        "southwest",
        "northeast",
        "northwest",
        "above",
        "whole",
        "plan",
        "now",
    ] = "now",
    storey: str | None = None,
    position: Point | None = None,
    target: Point | None = None,
    lens: Annotated[
        float | None, Field(description="millimetres; 24 inside, 35 outside")
    ] = None,
    width: int = 1280,
    height: int = 800,
) -> list[Any]:
    """Look, and return the picture. `plan` with a `storey` cuts the building above its floor.
    Or give `position` and `target`: for a room, stand in a corner with z 1.6 above the floor.
    `now` is what the user sees."""
    if position:
        ask("look", **{"from": position, "to": target, "lens": lens})
    elif view != "now" or storey:
        ask("look", view="plan" if storey else view, storey=storey, lens=lens)
    return [_picture(width, height)]


@server.tool()
def add_objects(objects: list[Thing]) -> list[dict[str, Any]]:
    """Put furniture, plants, people, cars, lamps or simple shapes. Returns their ids."""
    sent = [t.model_dump(mode="json", exclude_none=True) for t in objects]
    return ask("add_objects", objects=sent)


@server.tool()
def objects() -> list[dict[str, Any]]:
    """What was added, with ids."""
    return ask("objects")


@server.tool()
def remove_objects(ids: list[int] | None = None) -> str:
    """Take objects away; all of them without `ids`. The others get new ids."""
    return ask("remove_objects", ids=ids)


@server.tool()
def change_elements(
    guids: list[str],
    move: Point | None = None,
    turn: float | None = None,
    size: Annotated[
        tuple[float, float, float] | None,
        Field(description="width, depth, height in metres"),
    ] = None,
    hidden: bool | None = None,
) -> str:
    """Move, turn, resize or hide elements of any building that is open, without changing its
    file. For a building that was made here, prefer `change_building`."""
    return ask(
        "change_elements", guids=guids, move=move, turn=turn, size=size, hidden=hidden
    )


@server.tool()
def paint(
    finish: str, material: str | None = None, guids: list[str] | None = None
) -> str:
    """Give another finish to everything that has a `material`, or to some elements.
    `finish`: from `library`, "paint#rrggbb", or "original"."""
    return ask("paint", finish=finish, material=material, guids=guids)


@server.tool()
def sky(
    hour: Annotated[float | None, Field(ge=0, le=24, description="solar time")] = None,
    day: Annotated[str | None, Field(description="2026-06-21")] = None,
    weather: Literal["clear", "cloudy", "fog", "rain", "snow"] | None = None,
    strength: Annotated[float | None, Field(ge=0, le=1)] = None,
) -> str:
    """The sun of a day and an hour at the place of the building, and the weather. Lamps show
    at night, after 21 in summer."""
    return ask("sky", hour=hour, day=day, weather=weather, strength=strength)


@server.tool()
def surroundings(street: bool = True, lamps_in_rooms: bool = False) -> str:
    """At once: a street with neighbours, trees and passers-by; a lamp in each closed room."""
    done = [ask("street")] if street else []
    if lamps_in_rooms:
        done.append(ask("light_rooms"))
    return "; ".join(done)


@server.tool()
def undo() -> str:
    """Undo the last change of objects, finishes or elements."""
    return ask("undo")


@server.tool()
def open_file(path: str) -> str:
    """Open a building: .ifc, .scene, .udatasmith, or a 3D model. An absolute path."""
    return ask("open_file", path=path)


@server.tool()
def save(
    path: Annotated[str, Field(description="absolute; .jpg, .png, .pdf or .scene")],
    width: int = 3840,
    height: int = 2160,
) -> str:
    """Save what is open. The end of the name says what: .jpg or .png is a photo of the
    current view, .pdf the presentation board with plans, elevations, a section and the
    quantities at a true scale, .scene the project with all its changes."""
    end = path.lower().rsplit(".", 1)[-1]
    if end in ("jpg", "png"):
        return ask("save_photo", path=path, width=width, height=height)
    if end in ("pdf", "scene"):
        return ask("save_board" if end == "pdf" else "save_project", path=path)
    raise ToolError("the path ends with .jpg, .png, .pdf or .scene")


@server.tool()
def save_film(
    path: Annotated[str, Field(description="absolute, .mp4")],
    views: Annotated[list[View], Field(min_length=2)],
    fps: int = 30,
    width: int = 1920,
    height: int = 1080,
) -> str:
    """Make a film that flies through views, in order. The sun goes from the hour of one to
    the hour of the next; people and cars that have a way move. It takes a few minutes."""
    sent = [v.model_dump(mode="json", by_alias=True, exclude_none=True) for v in views]
    return ask("save_film", path=path, views=sent, fps=fps, width=width, height=height)


def main() -> None:
    server.run("stdio")


if __name__ == "__main__":
    main()
