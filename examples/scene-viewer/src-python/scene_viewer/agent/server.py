"""The MCP server: what an AI agent can ask to Scene Viewer.

Started by the agent, for example: `claude mcp add scene-viewer -- uv run scene-viewer-mcp`.
"""

import base64
import io
import json
from pathlib import Path
from typing import Annotated, Any, Literal

from mcp.server.mcpserver import Image, MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from PIL import Image as Picture
from pydantic import BaseModel, ConfigDict, Field

from scene_viewer.agent.link import AppError, Link
from scene_viewer.errors import SceneError
from scene_viewer.services import attachments, skills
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
    """What is open: storeys, rooms with their area, height, perimeter, length and width, how many elements of each kind, the
    box around the building, the sky. A room that is
    `measured` is not in the file: it was found between the walls, and named by the texts of
    the plan when there are some; `at` is a point on its floor, `outside` a balcony or a
    terrace. Without rooms at all, the walls do not close: say so, and measure on a plan."""
    return ask("describe")


@server.tool(structured_output=False)
def check(
    number: Annotated[
        int | None, Field(ge=0, description="of one in the list: to see it")
    ] = None,
) -> list[Any]:
    """What the architect should look at in the project: doors that are too low or narrow,
    elements that are there twice, floors of glass, rooms without a name, a door or a
    window, or too low. Without `number`, the list; with one, a picture: the building is cut
    over it, seen from above, and what it is about is selected. Only shapes are measured and
    no building code is applied: say so, and never that all the rest is right. For a project
    of ArchiCAD, first bring its last state with `open_other`; nothing is changed there."""
    said = ask("check", number=number)
    if number is None:
        return [json.dumps(said, ensure_ascii=False)]
    return [f"{said['problem']}, {said['storey']}: {said['what']}", _picture()]


@server.tool()
def elements(
    kind: str | None = None, storey: str | None = None, name: str | None = None
) -> list[dict[str, Any]]:
    """The elements of the building: guid, name, kind, area, volume, place, size, `material`
    (what it is built with) and `surfaces` (what is seen of it: the names for `paint`).
    Each word filters, wherever it is in the text. Without any, a large building is
    summed up."""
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
    focus: Annotated[
        list[str] | None, Field(description="guids: come close to these elements")
    ] = None,
    focus_object: Annotated[int | None, Field(description="or to this object")] = None,
    keep_cut: Annotated[bool, Field(description="stay cut, after `cut`")] = False,
    width: Annotated[int, Field(ge=64, le=3840)] = 1280,
    height: Annotated[int, Field(ge=64, le=2160)] = 800,
) -> list[Any]:
    """Look, and return the picture; the user sees it too. `plan` with a `storey` cuts the
    building above its floor. Or give `position` and `target`: for a room, stand in a corner
    with z 1.6 above the floor. Or come close with `focus`. `now` is what the user sees."""
    _look(
        Shot(
            view=view,
            storey=storey,
            position=position,
            target=target,
            lens=lens,
            keep_cut=keep_cut,
        )
    )
    if focus or focus_object is not None:
        ask("focus", guids=focus, object=focus_object)
    return [_picture(width, height)]


class Shot(BaseModel):
    model_config = ConfigDict(extra="forbid")
    view: str = Field(default="now", description="as for `picture`")
    storey: str | None = None
    position: Point | None = None
    target: Point | None = None
    lens: float | None = None
    keep_cut: bool = False


def _look(shot: Shot) -> None:
    view = "plan" if shot.storey else shot.view
    if shot.position:
        where = {"from": shot.position, "to": shot.target}
    elif view != "now":
        where = {"view": view, "storey": shot.storey}
    else:
        if shot.lens:
            ask("style", lens=shot.lens)
        return
    ask("look", **where, lens=shot.lens, keep_cut=shot.keep_cut)


@server.tool(structured_output=False)
def pictures(
    shots: Annotated[list[Shot], Field(min_length=1, max_length=8)],
    width: Annotated[int, Field(ge=64, le=1920)] = 960,
    height: Annotated[int, Field(ge=64, le=1200)] = 600,
) -> list[Any]:
    """Several pictures at once, to check a building from all sides. The view of the user is
    then as it was."""
    ask("view_keep")
    shown: list[Any] = []
    try:
        for shot in shots:
            _look(shot)
            name = shot.storey or (str(shot.position) if shot.position else shot.view)
            shown += [f"{name}:", _picture(width, height)]
    finally:
        ask("view_back")
    return shown


@server.tool()
def look(
    shot: Shot,
    focus: list[str] | None = None,
    focus_object: int | None = None,
) -> str:
    """Move the view of the user, without a picture."""
    _look(shot)
    if focus or focus_object is not None:
        ask("focus", guids=focus, object=focus_object)
    return "done"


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
    """Give another finish to everything that has a surface (`material`), or to some elements.
    `finish`: from `library`, "paint#rrggbb", or "original": as in the file. A project of
    ArchiCAD comes with the colours that its architect chose: look before you change them, and
    never paint a whole building in one colour unless it was asked in these words."""
    return ask("paint", finish=finish, material=material, guids=guids)


@server.tool()
def sky(
    hour: Annotated[float | None, Field(ge=0, le=24, description="solar time")] = None,
    day: Annotated[str | None, Field(description="2026-06-21")] = None,
    weather: Literal["clear", "cloudy", "fog", "rain", "snow"] | None = None,
    strength: Annotated[float | None, Field(ge=0, le=1)] = None,
    ground: Literal["grass", "sand"] | None = None,
) -> str:
    """The sun of a day and an hour at the place of the building, and the weather. Lamps show
    at night, after 21 in summer."""
    return ask(
        "sky", hour=hour, day=day, weather=weather, strength=strength, ground=ground
    )


@server.tool()
def surroundings(street: bool = True, lamps_in_rooms: bool = False) -> str:
    """At once: a street with neighbours, trees and passers-by; lamps in each room, balcony and
    covered terrace, for its size and its use. They show at night."""
    done = [ask("street")] if street else []
    if lamps_in_rooms:
        done.append(ask("light_rooms"))
    return "; ".join(done)


@server.tool()
def change_object(
    object_id: int,
    at: Place | None = None,
    turn: Annotated[float | None, Field(description="degrees; 0 faces south")] = None,
    size: float | tuple[float, float, float] | None = None,
    finish: Annotated[str | None, Field(description="of a shape")] = None,
    power: float | None = None,
    warmth: float | None = None,
    way: Annotated[list[Point] | None, Field(description="[] stops it")] = None,
) -> Any:
    """Move, turn, resize, light or send an object that is there, from `objects`. What
    is left out stays as it is."""
    if at is not None and len(at) == 2:
        at = (*at, _height(object_id))
    return ask(
        "change_object",
        id=object_id,
        at=at,
        turn=turn,
        size=size,
        finish=finish,
        power=power,
        warmth=warmth,
        way=way,
    )


def _height(number: int) -> float:
    for item in ask("objects"):
        if item["id"] == number:
            return item["at"][2]
    raise ToolError(f"no object {number}")


@server.tool()
def copy(guid: str | None = None, object_id: int | None = None) -> Any:
    """A copy of an element or of an object, beside it. It is an object: move it with
    `change_object`."""
    return ask("copy", guid=guid, object=object_id)


@server.tool()
def restore_elements(guids: list[str]) -> str:
    """Put elements back where the file has them, with their size."""
    return ask("restore", guids=guids)


@server.tool()
def show(
    do: Literal["hide", "show", "only", "all"],
    guids: list[str] | None = None,
    kind: Annotated[str | None, Field(description="Roof, Wall, Window...")] = None,
    storey: str | None = None,
) -> str:
    """What is visible. `only` hides the others: to look inside, hide the roof, or show only
    one storey. `all` brings everything back."""
    return ask("show", do=do, guids=guids, kind=kind, storey=storey)


@server.tool()
def select(
    guids: list[str] | None = None,
    kind: str | None = None,
    storey: str | None = None,
    object_id: int | None = None,
) -> str:
    """Select, to show the user what you speak about. Nothing given: nothing selected. What
    the user has selected is in `state`."""
    return ask("select", guids=guids, kind=kind, storey=storey, object=object_id)


@server.tool()
def cut(
    below: Annotated[
        float | None, Field(description="keep what is under this z")
    ] = None,
    west_of: Annotated[float | None, Field(description="keep x under this")] = None,
    north_of: Annotated[float | None, Field(description="keep y over this")] = None,
    storey: Annotated[str | None, Field(description="cut above its floor")] = None,
) -> str:
    """Cut the building open, in metres. Nothing given: whole again. To see the cut, look
    with `keep_cut`: a section from the south is `north_of` with the view south."""
    return ask("cut", below=below, west_of=west_of, north_of=north_of, storey=storey)


@server.tool()
def style(
    lens: Annotated[float | None, Field(ge=8, le=200, description="mm")] = None,
    exposure: Annotated[float | None, Field(ge=-2, le=2, description="stops")] = None,
    white_model: Annotated[bool | None, Field(description="as cardboard")] = None,
    movement: Annotated[bool | None, Field(description="people, cars, trees")] = None,
) -> str:
    """How the view is rendered."""
    return ask(
        "style",
        lens=lens,
        exposure=exposure,
        white_model=white_model,
        movement=movement,
    )


@server.tool()
def state() -> dict[str, Any]:
    """What the user sees and has selected: camera, look, selection, materials, open panel,
    recording, whether something can be undone."""
    return ask("state")


@server.tool()
def properties(guid: str) -> dict[str, Any]:
    """All that the file says about an element: its property sets and quantities."""
    return ask("properties", guid=guid)


@server.tool()
def schedule(
    path: Annotated[str | None, Field(description="absolute, .csv: to save it")] = None,
) -> Any:
    """The quantities: how many of each, areas, volumes, and the measures of each room."""
    return ask("schedule", path=path)


@server.tool()
def measure(
    start: Point,
    end: Point,
) -> str:
    """The distance between two points, drawn in the view."""
    return ask("measure", **{"from": start, "to": end})


@server.tool()
def clear_measures() -> str:
    """Take the measures away from the view."""
    return ask("measure", clear=True)


@server.tool()
def walk(on: bool = True, to: Point | None = None) -> str:
    """Visit on foot, at the height of the eyes, with walls that stop. `to`: go to this point
    of a floor. The user can go on with the arrows."""
    return ask("walk", on=on, to=to)


@server.tool()
def window(
    panel: Literal[
        "details",
        "chat",
        "objects",
        "materials",
        "sky",
        "look",
        "section",
        "schedule",
        "none",
    ]
    | None = None,
    full_screen: bool | None = None,
) -> str:
    """Open a panel of the app, or show only the building on the whole screen."""
    return ask("window", panel=panel, full_screen=full_screen)


@server.tool()
def record(
    path: Annotated[
        str | None, Field(description="absolute, .mp4: stop, and save it there")
    ] = None,
) -> str:
    """Film what happens in the view, live: call it to start, do things, then call it with a
    `path`. For a film with a smooth camera, use `save_film`."""
    return ask("record", path=path)


@server.tool()
def undo() -> str:
    """Undo the last change of objects, finishes or elements."""
    return ask("undo")


@server.tool()
def redo() -> str:
    """Do again what was undone."""
    return ask("redo")


@server.tool()
def open_other(
    what: Annotated[
        Literal["archicad", "house", "city"],
        Field(description="the project open in ArchiCAD, or an example"),
    ],
) -> str:
    """Open what is not a file. From ArchiCAD, it takes up to some minutes."""
    return ask("open_other", what=what)


@server.tool(structured_output=False)
def read_attachment(
    file: Annotated[str, Field(description="its path, or its name")],
    page: Annotated[int, Field(ge=1, description="of a PDF; the part of a text")] = 1,
) -> list[Any]:
    """Read a file that the user attached in the chat: a picture, a page of a PDF with its
    words, the text of an office document or of any text file."""
    try:
        reading = attachments.read(attachments.from_agent(file), page)
    except SceneError as e:
        raise ToolError(str(e)) from None
    shown = [Image(data=reading.picture, format="jpeg")] if reading.picture else []
    return [reading.text, *shown]


@server.tool()
def open_file(path: str) -> str:
    """Open a building: .ifc, .scene, .udatasmith, or a 3D model. An absolute path."""
    return ask("open_file", path=path)


@server.tool(structured_output=False)
def render(
    path: Annotated[
        str | None, Field(description="absolute, .jpg: to save it there too")
    ] = None,
    width: Annotated[int, Field(ge=320, le=3840)] = 1920,
    height: Annotated[int, Field(ge=180, le=3840)] = 1080,
    quality: Literal["draft", "good", "best"] = "good",
) -> list[Any]:
    """A realistic picture of the current view, with the light of a real camera, made by the
    Blender of this computer. It shows what the view shows: first choose the view with
    `look`, the hour with `sky`, and put a street, plants and lamps with `surroundings`: a
    building alone on its land does not look real. One minute or more: try with "draft"."""
    samples = {"draft": 24, "good": 128, "best": 512}[quality]
    said = ask("render", path=path, width=width, height=height, samples=samples)
    return [Image(data=_smaller(base64.b64decode(said["jpeg"])), format="jpeg")]


def _smaller(jpeg: bytes) -> bytes:
    """Large enough to be looked at."""
    with Picture.open(io.BytesIO(jpeg)) as picture:
        picture.thumbnail((1280, 1280))
        out = io.BytesIO()
        picture.save(out, "JPEG", quality=90)
    return out.getvalue()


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
    quick: Annotated[
        bool, Field(description="some times faster to make, with a simpler light")
    ] = False,
) -> str:
    """Make a film that flies through views, in order, in straight lines: it goes through
    walls. To visit the inside, use `film_visit`. The sun goes from the hour of one to
    the hour of the next; people and cars that have a way move. It takes a few minutes."""
    sent = [v.model_dump(mode="json", by_alias=True, exclude_none=True) for v in views]
    return ask(
        "save_film",
        path=path,
        views=sent,
        fps=fps,
        width=width,
        height=height,
        quick=quick,
    )


@server.tool()
def film_visit(
    path: Annotated[
        str | None,
        Field(description="absolute, .mp4; without it, the visit plays in the window"),
    ] = None,
    rooms: Annotated[
        list[str] | None,
        Field(description="only these: names, or storeys; all of them by default"),
    ] = None,
    start: Annotated[
        Point | None, Field(description="on the ground, in front of another entrance")
    ] = None,
    around: Annotated[
        float,
        Field(ge=2, le=30, description="seconds to look around a room with one door"),
    ] = 11.5,
    speed: Annotated[float, Field(ge=0.3, le=3, description="metres per second")] = 1,
    lens: Annotated[float, Field(ge=12, le=50, description="mm")] = 20,
    fps: Annotated[int, Field(ge=10, le=60)] = 60,
    width: Annotated[int, Field(ge=320, le=3840)] = 1920,
    height: Annotated[int, Field(ge=180, le=2160)] = 1080,
    quick: Annotated[
        bool, Field(description="some times faster to make, with a simpler light")
    ] = False,
) -> dict[str, Any]:
    """Film a visit on foot, as a person does it: in by the entrance, through the doors, up
    the stairs, and a look around each room: at the furniture, the windows, the far end. The
    way is found by itself, never through a wall; the doors on it are open; stairs and
    corridors are only walked through. Ask first without `path`: it plays at once in the
    window, at its real speed, and tells the length, the order of the rooms and those that no
    door nor stair leads to. Say it to the user when some are missing. A visit of several
    minutes takes long to film: propose `quick`, or fewer `rooms`.
    The user sees the film in the chat."""
    return ask(
        "film_visit",
        path=path,
        rooms=rooms,
        start=start,
        around=around,
        speed=speed,
        lens=lens,
        fps=fps,
        width=width,
        height=height,
        quick=quick,
    )


@server.tool()
def read_skill(
    path: Annotated[
        str,
        Field(description="absolute: the SKILL.md of a skill, or a file beside it"),
    ],
) -> str:
    """Read a file of a skill that is installed on this computer, and nothing else."""
    try:
        return skills.read(Path(path))
    except SceneError as e:
        raise ToolError(str(e)) from None


def main() -> None:
    server.run("stdio")


if __name__ == "__main__":
    main()
