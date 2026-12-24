"""Makes the building of a `Design`: a real IFC file, that other programs open too."""

import math
from pathlib import Path
from typing import Any

from scene_viewer.errors import SceneError
from scene_viewer.services import joints, roofs
from scene_viewer.services.design import Design, Point, Stair, Storey
from scene_viewer.services.ifc_writer import MATERIALS, IfcHouse, Look

RISER = 0.18  # metres: the height of a comfortable step
HEADROOM = 2.1  # metres free over the steps


def make(design: Design, path: Path) -> Path:
    try:
        house = _Maker(design).house
    except ValueError as e:
        raise SceneError(f"this building cannot be made: {e}") from None
    path.parent.mkdir(parents=True, exist_ok=True)
    house.file.write(str(path))
    return path


class _Maker:
    def __init__(self, design: Design) -> None:
        self.design = design
        colours = {
            n: _look(m.color, m.transparency) for n, m in design.materials.items()
        }
        self._known(colours)
        place = design.site
        self.house = IfcHouse(
            design.storeys[0].height,
            min(s.outer_thickness for s in design.storeys),
            design.name,
            (place.name, _degrees(place.latitude), _degrees(place.longitude)),
            colours,
        )
        elevation = 0.0
        below: Storey | None = None
        for storey in design.storeys:
            own = self.house.storey(storey.name, elevation)
            self._storey(storey, own, below)
            elevation += storey.height
            below = storey
        if design.roof:
            roofs.add(self.house, own, design.storeys[-1], design.roof)

    def _known(self, colours: dict[str, Look]) -> None:
        used = {m for s in self.design.storeys for m in _materials(s)}
        if self.design.roof:
            used.add(self.design.roof.material)
        unknown = sorted(used - set(MATERIALS) - set(colours))
        if unknown:
            raise ValueError(
                f"give a colour in `materials` to {', '.join(unknown)}; "
                f"already known: {', '.join(sorted(MATERIALS))}"
            )

    def _storey(self, storey: Storey, own: Any, below: Storey | None) -> None:
        house = self.house
        outline = joints.counter_clockwise(storey.footprint)
        floor = house.slab(
            "IfcSlab",
            f"Slab, {storey.name}",
            own,
            outline,
            storey.slab,
            0,
            storey.slab_material,
        )
        if below:
            self._cover(below, outline, storey, own)
        for stair in below.stairs if below else []:
            house.hole(floor, _well(stair, below.height), own.Elevation, storey.slab)
        if storey.floor_material:
            inside = joints.inset(outline, storey.outer_thickness)
            cover = house.slab(
                "IfcCovering",
                f"Floor, {storey.name}",
                own,
                inside,
                0.02,
                0.02,
                storey.floor_material,
            )
            for stair in below.stairs if below else []:
                house.hole(
                    cover, _well(stair, below.height), own.Elevation + 0.02, 0.02
                )
        self._walls(storey, own)
        for stair in storey.stairs:
            self._stair(stair, storey, own)
        for i, column in enumerate(storey.columns, 1):
            (x, y), half = column.at, column.size / 2
            square = [
                (x - half, y - half),
                (x + half, y - half),
                (x + half, y + half),
                (x - half, y + half),
            ]
            high = self._free(storey)
            house.slab(
                "IfcColumn", f"Column {i}", own, square, high, high, column.material
            )
        for slab in storey.slabs:
            points = joints.counter_clockwise(slab.outline)
            house.slab(
                "IfcSlab",
                slab.name,
                own,
                points,
                slab.thickness,
                slab.top,
                slab.material,
            )
        for room in storey.rooms:
            points = joints.counter_clockwise(room.outline)
            house.slab("IfcSpace", room.name, own, points, self._free(storey), 0, None)

    def _cover(
        self, below: Storey, outline: list[Point], storey: Storey, own: Any
    ) -> None:
        """A roof over what the next storey leaves open: it may be smaller, or further back."""
        under = joints.counter_clockwise(below.footprint)
        if not joints.uncovered(under, outline):
            return
        name = f"Roof over {below.name}"
        roof = self.house.slab(
            "IfcRoof", name, own, under, storey.slab, 0, storey.slab_material
        )
        self.house.hole(roof, outline, own.Elevation, storey.slab)

    def _free(self, storey: Storey) -> float:
        """From the floor to the slab above; the last storey keeps its whole height."""
        storeys = self.design.storeys
        above = storeys[storeys.index(storey) + 1 :]
        return storey.height - (above[0].slab if above else 0)

    def _walls(self, storey: Storey, own: Any) -> None:
        walls = [*joints.outer_walls(storey), *storey.walls]
        for i, (wall, start, end, added) in enumerate(joints.joined(walls)):
            length = math.dist(start, end)
            height = wall.height or self._free(storey)
            holes = []
            for hole in wall.openings:
                at = hole.at + added
                name = f"{storey.name}, {wall.name or f'wall {i}'}"
                if at < 0.02 or at + hole.width > length - 0.02:
                    raise ValueError(
                        f"{name}: the {hole.kind} at {hole.at + 0:.2f} does not fit in {length:.2f} m"
                    )
                if hole.sill + hole.height > height:
                    raise ValueError(f"{name}: the {hole.kind} is higher than the wall")
                holes.append((hole.kind, at, hole.sill, hole.width, hole.height))
            for a in range(len(holes)):
                for b in range(a):
                    if (
                        holes[a][1] < holes[b][1] + holes[b][3]
                        and holes[b][1] < holes[a][1] + holes[a][3]
                    ):
                        raise ValueError(
                            f"{storey.name}, {wall.name}: two openings overlap"
                        )
            # the writer puts the thickness on the left of the line
            x, y = (end[0] - start[0]) / length, (end[1] - start[1]) / length
            half = wall.thickness / 2
            corner = (start[0] + y * half, start[1] - x * half)
            other = (end[0] + y * half, end[1] - x * half)
            name = wall.name or f"Wall {i}"
            self.house.wall(
                name, own, corner, other, wall.thickness, wall.material, holes, height
            )

    def _stair(self, stair: Stair, storey: Storey, own: Any) -> None:
        count = _steps(storey.height)
        rise = storey.height / count
        vertices: list[tuple[float, float, float]] = []
        faces: list[list[int]] = []
        for i in range(count - 1):  # the last step is the floor above
            top = (i + 1) * rise
            low = max(0.0, top - rise - 0.14)
            first = len(vertices)
            corners = _strip(stair, i * stair.going, (i + 1) * stair.going)
            vertices += [(x, y, z) for z in (low, top) for x, y in corners]
            faces += [[first + v for v in face] for face in roofs.BOX]
        self.house.mesh("IfcStair", "Stair", own, vertices, faces, stair.material)


def _materials(storey: Storey) -> list[str]:
    parts = [*storey.walls, *storey.stairs, *storey.columns, *storey.slabs]
    own = [storey.outer_material, storey.slab_material, storey.floor_material]
    return [m for m in (*own, *(p.material for p in parts)) if m]


def _steps(height: float) -> int:
    return max(2, round(height / RISER))


def _strip(stair: Stair, near: float, far: float) -> list[Point]:
    """Between two distances along the stair, counter-clockwise."""
    turn = math.radians(stair.direction)
    x, y = math.cos(turn), math.sin(turn)
    half = stair.width / 2
    (sx, sy) = stair.start
    return [
        (sx + x * along - y * side, sy + y * along + x * side)
        for along, side in ((near, -half), (far, -half), (far, half), (near, half))
    ]


def _well(stair: Stair, height: float) -> list[Point]:
    """The hole over a stair: from where a head would touch the slab, to its end."""
    count = _steps(height)
    free = max(0, math.floor((height - HEADROOM - 0.3) / (height / count)))
    return _strip(stair, free * stair.going, (count - 1) * stair.going)


def _look(color: str, transparency: float) -> Look:
    red, green, blue = (int(color[i : i + 2], 16) / 255 for i in (1, 3, 5))
    return (red, green, blue), transparency


def _degrees(value: float) -> tuple[int, int, int]:
    """IFC wants degrees, minutes, seconds, all of the same sign."""
    sign = -1 if value < 0 else 1
    seconds = round(abs(value) * 3600)
    return sign * (seconds // 3600), sign * (seconds // 60 % 60), sign * (seconds % 60)
