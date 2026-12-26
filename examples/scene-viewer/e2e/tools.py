"""Use every tool of the MCP server on the real app: `uv run python e2e/tools.py`.

The app opens by itself, with its own temporary files, and is closed at the end.
"""

import asyncio
import json
import os
import signal
import sys
import tempfile
from pathlib import Path
from typing import Any

TMP = Path(tempfile.mkdtemp())
os.environ["SCENE_VIEWER_DATA"] = str(TMP)

from scene_viewer.agent.server import server  # noqa: E402
from scene_viewer.services import realistic  # noqa: E402

used: set[str] = set()
wrong: list[str] = []


async def call(tool: str, **arguments: Any) -> Any:
    """Its answer; pictures are counted as `<picture>`."""
    used.add(tool)
    result = await server.call_tool(tool, arguments)
    blocks = getattr(result, "content", result)
    said = [
        b.text if b.type == "text" else f"<picture {len(b.data) // 1000} kB>"
        for b in blocks
    ]
    structured = getattr(result, "structured_content", None)
    print(f"{tool}: {str(said)[:150]}")
    if isinstance(structured, dict):
        return structured.get("result", structured)
    if len(said) == 1:
        try:
            return json.loads(said[0])
        except ValueError:
            return said[0]
    return said


def check(what: str, ok: bool) -> None:
    if not ok:
        wrong.append(what)
        print(f"  WRONG: {what}")


async def main() -> None:  # noqa: PLR0915 - one after the other
    await call("open_other", what="house")
    about = await call("describe")
    check("the house has storeys", len(about["storeys"]) == 2)
    check("nothing is wrong in the house", await call("check") == [])
    walls = await call("elements", kind="Wall")
    wall = walls[0]["guid"]
    check("properties", bool(await call("properties", guid=wall)))

    await call("select", guids=[wall])
    await call("style", lens=24, exposure=0.5, white_model=True, movement=False)
    state = await call("state")
    check("selected", state["selected"] == [wall])
    check("the look", state["style"]["white_model"] and state["camera"]["lens"] == 24)
    await call("style", lens=35, exposure=0, white_model=False, movement=True)

    shown = await call("picture", view="southwest")
    check("a picture", "<picture" in str(shown))
    await call("picture", focus=[wall], width=640, height=400)
    before = (await call("state"))["camera"]
    shots = [
        {"view": "north"},
        {"storey": about["storeys"][0]["name"]},
        {"position": [20, -20, 5], "target": [0, 0, 2]},
    ]
    many = await call("pictures", shots=shots, width=480, height=300)
    check("three pictures", str(many).count("<picture") == 3)
    check("the view is back", (await call("state"))["camera"] == before)
    await call("look", shot={"view": "south"})

    await call("cut", north_of=2.0)
    await call("picture", view="south", keep_cut=True, width=640, height=400)
    await call("cut")
    check("only walls", "are hidden" in str(await call("show", do="only", kind="Wall")))
    check("all is back", str(await call("show", do="all")).startswith("0"))

    await call("library")
    things = [
        {"kind": "tree", "at": [-6, -8]},
        {"kind": "shape:box", "at": [8, -8], "size": [1, 1, 1], "finish": "brick"},
        {"kind": "lamp:bulb", "at": [2, 2, 2.4]},
    ]
    added = await call("add_objects", objects=things)
    tree, box, lamp = [a["id"] for a in added]
    await call("change_object", object_id=tree, at=[-7, -9], turn=90, size=1.5)
    await call("change_object", object_id=box, finish="paint#336699")
    await call("change_object", object_id=lamp, power=2, warmth=4000)
    now = {o["id"]: o for o in await call("objects")}
    check(
        "moved and turned", now[tree]["at"][:2] == [-7, -9] and now[tree]["turn"] == 90
    )
    check("another finish", "336699" in now[box]["kind"])
    await call("copy", object_id=tree)
    await call("copy", guid=wall)
    check("two copies", len(await call("objects")) == len(now) + 2)
    await call("undo")
    await call("redo")
    await call("remove_objects", ids=[tree])

    await call("change_elements", guids=[wall], move=[0, 0, 1])
    await call("restore_elements", guids=[wall])
    await call("paint", finish="brick", guids=[wall])
    await call("sky", hour=20, day="2026-06-21", weather="rain")
    await call("surroundings", street=True, lamps_in_rooms=True)
    distance = await call("measure", start=[0, 0, 0], end=[3, 4, 0])
    check("5 metres", str(distance).startswith("5.000"))
    await call("clear_measures")
    check("quantities", bool((await call("schedule"))["elements"]))

    await call("walk", on=True)
    check("on foot", (await call("state"))["walking"])
    await call("walk", on=False)
    await call("window", panel="sky")
    check("a panel", (await call("state"))["panel"] == "sky")

    await call("record")
    await asyncio.sleep(2)
    await call("record", path=str(TMP / "live.mp4"))
    await call("schedule", path=str(TMP / "a.csv"))
    for name in ("a.jpg", "a.pdf", "a.scene"):
        await call("save", path=str(TMP / name), width=1280, height=720)
    views = [
        {"from": [20, -20, 6], "to": [0, 0, 2], "seconds": 1},
        {"from": [-20, -20, 6], "to": [0, 0, 2], "seconds": 1},
    ]
    film = {"fps": 10, "width": 640, "height": 360}
    await call("save_film", path=str(TMP / "a.mp4"), views=views, quick=True, **film)
    visit = await call("film_visit", start=[7.5, -4, 0])
    seen = [r["name"] for r in visit["rooms"]]
    check("all the rooms, up the stairs", len(seen) == 6 and not visit["not_reached"])
    await call("look", shot={"view": "south"})
    kept = (await call("state"))["camera"]
    small = {"fps": 10, "width": 640, "height": 360, "around": 2, "speed": 3}
    await call("film_visit", path=str(TMP / "visit.mp4"), rooms=["kitchen"], **small)
    check("the view is back after a visit", (await call("state"))["camera"] == kept)
    for name in (
        "visit.mp4",
        "live.mp4",
        "a.csv",
        "a.jpg",
        "a.pdf",
        "a.scene",
        "a.mp4",
    ):
        file = TMP / name
        check(f"{name} is saved", file.exists() and file.stat().st_size > 500)

    design = {
        "name": "Shed",
        "storeys": [
            {
                "name": "Ground",
                "height": 2.6,
                "footprint": [[0, 0], [5, 0], [5, 4], [0, 4]],
            }
        ],
    }
    await call("make_building", design=design)
    made = await call("read_design")
    check("the design", made["name"] == "Shed")
    change = {"path": "storeys/0/height", "value": 3}
    await call("change_building", changes=[change])
    check("a higher shed", (await call("read_design"))["storeys"][0]["height"] == 3)
    small = {"width": 320, "height": 180, "quality": "draft"}
    if realistic.find():
        await call("render", path=str(TMP / "real.jpg"), **small)
        check("a realistic picture", (TMP / "real.jpg").exists())
    else:
        used.add("render")  # no Blender on this computer
    await call("open_file", path=str(TMP / "a.scene"))
    skill = Path(__file__).parents[1] / "src-python/scene_viewer/skill/SKILL.md"
    check("a skill", "Scene Viewer" in str(await call("read_skill", path=str(skill))))

    # tested elsewhere: it needs a chat
    known = {t.name for t in await server.list_tools()} - {"read_attachment"}
    check(f"every tool is used, but {known - used}", known == used)


try:
    asyncio.run(main())
finally:
    for where in TMP.glob("doors/*/door.json"):
        os.kill(json.loads(where.read_text("utf-8"))["pid"], signal.SIGTERM)
print("WRONG:" if wrong else "all is well", *wrong, f"({len(used)} tools)")
sys.exit(1 if wrong else 0)
