"""Write the house of the demo, a real IFC file: `uv run python tools/sample_house.py`.

Its sizes are checked by tests/services/test_building.py.
"""

from pathlib import Path
from typing import Any

from scene_viewer.services.ifc_writer import IfcHouse, Opening, Point

OUT = Path(__file__).parents[1] / "src-python/scene_viewer/data/house.ifc"
LENGTH, WIDTH, STOREY, SLAB = 11.0, 8.0, 2.75, 0.25
OUTSIDE, INSIDE = 0.36, 0.12  # thickness of the walls


def rectangle(x0: float, y0: float, x1: float, y1: float) -> list[Point]:
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def outer_walls(
    house: IfcHouse,
    storey: Any,
    material: str,
    openings: dict[str, list[Opening]],
    height: float = STOREY,
) -> None:
    t = OUTSIDE
    sides = {
        "South": ((0, 0), (LENGTH - t, 0)),
        "East": ((LENGTH, 0), (LENGTH, WIDTH - t)),
        "North": ((LENGTH, WIDTH), (t, WIDTH)),
        "West": ((0, WIDTH), (0, t)),
    }
    for side, (start, end) in sides.items():
        house.wall(
            f"{side} wall",
            storey,
            start,
            end,
            t,
            material,
            openings.get(side, ()),
            height,
        )


def stairs(house: IfcHouse, storey: Any) -> None:
    """Fifteen steps along the north wall, each a block down to the one before."""
    steps, x0, y0, width = 16, 3.55, WIDTH - OUTSIDE - 1.0, 1.0
    rise, going = (STOREY + SLAB) / steps, 0.25
    vertices: list = []
    faces: list = []
    for i in range(steps - 1):
        x, top = x0 + i * going, (i + 1) * rise
        low = max(0.0, top - rise - 0.12)
        first = len(vertices)
        for z in (low, top):
            vertices += [
                (x, y0, z),
                (x + going, y0, z),
                (x + going, y0 + width, z),
                (x, y0 + width, z),
            ]
        box = [
            (3, 2, 1, 0),
            (4, 5, 6, 7),
            (0, 1, 5, 4),
            (1, 2, 6, 5),
            (2, 3, 7, 6),
            (3, 0, 4, 7),
        ]
        faces += [[first + v for v in face] for face in box]
    house.mesh("IfcStair", "Oak stairs", storey, vertices, faces, "Oak")


def roof(house: IfcHouse, storey: Any, eaves: float) -> None:
    """Two slopes of tiles, and the triangles of wall under them."""
    out, thick, rise = 0.7, 0.24, 2.6
    ridge, half = eaves + rise, WIDTH / 2
    slope = rise / half
    for name, side in (("South slope", -1), ("North slope", 1)):
        edge = half + side * (half + out)
        low = eaves - slope * out
        corners = [
            (-out, edge, low),
            (LENGTH + out, edge, low),
            (LENGTH + out, half, ridge),
            (-out, half, ridge),
        ]
        vertices = corners + [(x, y, z + thick) for x, y, z in corners]
        faces = [
            (0, 1, 2, 3),
            (7, 6, 5, 4),
            (0, 4, 5, 1),
            (1, 5, 6, 2),
            (2, 6, 7, 3),
            (3, 7, 4, 0),
        ]
        if side < 0:
            faces = [face[::-1] for face in faces]
        house.mesh(
            "IfcRoof", name, storey, vertices, [list(f) for f in faces], "Clay tiles"
        )
    for name, x in (("West gable", 0.0), ("East gable", LENGTH - OUTSIDE)):
        near = [(x, 0, eaves), (x, WIDTH, eaves), (x, half, ridge)]
        vertices = near + [(px + OUTSIDE, y, z) for px, y, z in near]
        faces = [[0, 2, 1], [3, 4, 5], [0, 1, 4, 3], [1, 2, 5, 4], [2, 0, 3, 5]]
        house.mesh("IfcWall", name, storey, vertices, faces, "Larch cladding")


def build() -> Any:
    house = IfcHouse(STOREY, OUTSIDE)
    t = OUTSIDE
    ground, first = (
        house.storey("Ground floor", 0.0),
        house.storey("First floor", STOREY + SLAB),
    )
    footprint = rectangle(0, 0, LENGTH, WIDTH)

    house.slab(
        "IfcSlab", "Ground slab", ground, footprint, SLAB + 0.1, -0.02, "Concrete"
    )
    house.slab(
        "IfcCovering",
        "Oak floor, ground",
        ground,
        rectangle(t, t, LENGTH - t, WIDTH - t),
        0.02,
        0.0,
        "Oak",
    )
    house.slab(
        "IfcSlab",
        "Terrace",
        ground,
        rectangle(1.0, -3.2, 8.0, 0),
        0.16,
        -0.05,
        "Larch cladding",
    )
    outer_walls(
        house,
        ground,
        "Lime plaster",
        {
            "South": [
                ("window", 1.2, 0.0, 2.6, 2.35),
                ("window", 4.6, 0.0, 2.6, 2.35),
                ("window", 8.4, 0.9, 1.4, 1.25),
            ],
            "East": [("window", 1.6, 0.9, 1.6, 1.25), ("window", 5.2, 1.3, 0.8, 0.8)],
            "North": [("door", 2.9, 0.0, 1.0, 2.15), ("window", 8.6, 0.9, 1.2, 1.25)],
            "West": [("window", 2.4, 0.9, 2.0, 1.25)],
        },
    )
    east = 7.6  # the wall between the living room and the kitchen side
    house.wall(
        "Kitchen wall",
        ground,
        (east, t),
        (east, WIDTH - t),
        INSIDE,
        "Gypsum board",
        [("door", 0.9, 0.0, 0.9, 2.05), ("door", 5.0, 0.0, 0.83, 2.05)],
    )
    house.wall(
        "Bathroom wall", ground, (east, 4.6), (LENGTH - t, 4.6), INSIDE, "Gypsum board"
    )
    stairs(house, ground)

    # the floor of the first storey, open over the stairs
    x0, x1, y = 3.45, 7.35, WIDTH - t - 1.05
    pieces = {
        "west": rectangle(0, 0, x0, WIDTH),
        "south": rectangle(x0, 0, x1, y),
        "east": rectangle(x1, 0, LENGTH, WIDTH),
        "north edge": rectangle(x0, WIDTH - t, x1, WIDTH),
    }
    for name, outline in pieces.items():
        house.slab(
            "IfcSlab",
            f"First floor slab, {name}",
            first,
            outline,
            SLAB,
            0.0,
            "Concrete",
        )
    outer_walls(house, first, "Larch cladding", {
        "South": [("window", 1.4, 0.9, 1.6, 1.3), ("window", 4.7, 0.0, 1.8, 2.2), ("window", 8.2, 0.9, 1.6, 1.3)],
        "East": [("window", 3.0, 0.9, 1.4, 1.3)],
        "North": [("window", 1.4, 0.9, 1.2, 1.3), ("window", 5.2, 1.2, 1.6, 0.9)],
        "West": [("window", 3.0, 0.9, 1.6, 1.3)],
    })  # fmt: skip
    house.wall(
        "Bedroom wall, west",
        first,
        (3.4, t),
        (3.4, WIDTH - t),
        INSIDE,
        "Gypsum board",
        [("door", 4.8, 0.0, 0.83, 2.05)],
    )
    house.wall(
        "Bedroom wall, east",
        first,
        (east, t),
        (east, WIDTH - t),
        INSIDE,
        "Gypsum board",
        [("door", 4.8, 0.0, 0.83, 2.05)],
    )
    roof(house, first, STOREY * 2 + SLAB)

    rooms = {
        ground: {
            "Living room": rectangle(t, t, east - INSIDE, WIDTH - t),
            "Kitchen": rectangle(east, t, LENGTH - t, 4.6),
            "Bathroom": rectangle(east, 4.6 + INSIDE, LENGTH - t, WIDTH - t),
        },
        first: {
            "Bedroom, west": rectangle(t, t, 3.4 - INSIDE, WIDTH - t),
            "Study": rectangle(3.4, t, east - INSIDE, y - 0.1),
            "Bedroom, east": rectangle(east, t, LENGTH - t, WIDTH - t),
        },
    }
    for storey, spaces in rooms.items():
        for name, outline in spaces.items():
            space = house.slab("IfcSpace", name, storey, outline, STOREY, 0.0, None)
            space.LongName = name
    return house.file


if __name__ == "__main__":
    OUT.parent.mkdir(exist_ok=True)
    build().write(str(OUT))
    print(OUT, OUT.stat().st_size // 1000, "kB")
