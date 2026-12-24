"""Write a building as an IFC file, piece by piece: walls with openings, slabs, meshes.

Metres; x to the east, y to the north, z up.
"""

# ruff: noqa: F401 (`ifc.style` only exists once its module is imported)

import uuid
from collections.abc import Sequence
from typing import Any

import ifcopenshell.api as ifc
import ifcopenshell.api.aggregate
import ifcopenshell.api.context
import ifcopenshell.api.feature
import ifcopenshell.api.geometry
import ifcopenshell.api.material
import ifcopenshell.api.project
import ifcopenshell.api.pset
import ifcopenshell.api.root
import ifcopenshell.api.spatial
import ifcopenshell.api.style
import ifcopenshell.api.unit
import numpy as np
from ifcopenshell import guid

Look = tuple[tuple[float, float, float], float]  # colour, transparency
MATERIALS: dict[str, Look] = {
    "Lime plaster": ((0.86, 0.83, 0.76), 0.0),
    "Larch cladding": ((0.55, 0.36, 0.20), 0.0),
    "Gypsum board": ((0.90, 0.90, 0.88), 0.0),
    "Concrete": ((0.58, 0.57, 0.55), 0.0),
    "Oak": ((0.62, 0.45, 0.28), 0.0),
    "Clay tiles": ((0.52, 0.24, 0.16), 0.0),
    "Aluminium": ((0.16, 0.17, 0.18), 0.0),
    "Glass": ((0.55, 0.68, 0.72), 0.72),
}

Point = tuple[float, float]
Opening = tuple[
    str, float, float, float, float
]  # kind, along the wall, sill, width, height


class IfcHouse:
    """`height`: of a storey. Walls thicker than `outside` are the ones that carry."""

    def __init__(
        self,
        height: float,
        outside: float,
        name: str = "Larch House",
        site: tuple[str, tuple, tuple] = ("Chamonix", (45, 55, 25), (6, 52, 8)),
        materials: dict[str, Look] | None = None,
    ) -> None:
        """`site`: its name, latitude and longitude in degrees, minutes, seconds."""
        self.height, self.outside = height, outside
        self._names: dict[str, int] = {}
        self.file: Any = ifc.project.create_file()
        project = ifc.root.create_entity(self.file, ifc_class="IfcProject", name=name)
        metres = {"is_metric": True, "raw": "METERS"}
        ifc.unit.assign_unit(self.file, length=metres)
        model = ifc.context.add_context(self.file, context_type="Model")
        self.body = ifc.context.add_context(
            self.file,
            context_type="Model",
            context_identifier="Body",
            target_view="MODEL_VIEW",
            parent=model,
        )
        looks = {**MATERIALS, **(materials or {})}
        self.styles = {name: self._style(name, *look) for name, look in looks.items()}
        self.materials = {
            name: ifc.material.add_material(self.file, name=name) for name in looks
        }
        place, latitude, longitude = site
        ground = ifc.root.create_entity(self.file, ifc_class="IfcSite", name=place)
        ground.RefLatitude, ground.RefLongitude = latitude, longitude
        building = ifc.root.create_entity(self.file, ifc_class="IfcBuilding", name=name)
        self._inside(project, ground)
        self._inside(ground, building)
        self.building = building

    def storey(self, name: str, elevation: float) -> Any:
        storey = ifc.root.create_entity(
            self.file, ifc_class="IfcBuildingStorey", name=name
        )
        storey.Elevation = elevation
        self._place(storey, (0, 0, elevation))
        self._inside(self.building, storey)
        return storey

    def add(
        self,
        kind: str,
        name: str,
        storey: Any,
        shape: Any,
        material: str | None,
        at: Sequence[float] = (0, 0, 0),
        turn: float = 0,
    ) -> Any:
        element = ifc.root.create_entity(self.file, ifc_class=kind, name=name)
        element.GlobalId = self._guid(f"{storey.Name}/{kind}/{name}")
        self._place(element, at, turn)
        ifc.geometry.assign_representation(
            self.file, product=element, representation=shape
        )
        if kind == "IfcSpace":
            self._inside(storey, element)
        else:
            ifc.spatial.assign_container(
                self.file, relating_structure=storey, products=[element]
            )
        if material:
            ifc.style.assign_representation_styles(
                self.file, shape_representation=shape, styles=[self.styles[material]]
            )
            ifc.material.assign_material(
                self.file, products=[element], material=self.materials[material]
            )
        return element

    def slab(
        self,
        kind: str,
        name: str,
        storey: Any,
        outline: list[Point],
        thickness: float,
        z: float,
        material: str | None,
    ) -> Any:
        """`z`: its top, from the floor level of the storey (its bottom for a space)."""
        shape = ifc.geometry.add_slab_representation(
            self.file,
            context=self.body,
            depth=thickness,
            polyline=[*outline, outline[0]],
        )
        bottom = z if kind == "IfcSpace" else z - thickness
        return self.add(
            kind, name, storey, shape, material, (0, 0, storey.Elevation + bottom)
        )

    def wall(
        self,
        name: str,
        storey: Any,
        start: Point,
        end: Point,
        thickness: float,
        material: str,
        openings: Sequence[Opening] = (),
        height: float | None = None,
    ) -> Any:
        """Its thickness is on the left, going from `start` to `end`."""
        along = np.subtract(end, start)
        length, turn = float(np.hypot(*along)), float(np.arctan2(along[1], along[0]))
        base = storey.Elevation
        shape = ifc.geometry.add_wall_representation(
            self.file,
            context=self.body,
            length=length,
            height=height or self.height,
            thickness=thickness,
        )
        wall = self.add("IfcWall", name, storey, shape, material, (*start, base), turn)
        outside = thickness >= self.outside
        self._properties(
            wall,
            "Pset_WallCommon",
            IsExternal=outside,
            LoadBearing=outside,
            ThermalTransmittance=0.18 if outside else None,
        )
        for i, opening in enumerate(openings, 1):
            self._opening(
                wall, f"{name} {i}", storey, (start, turn, thickness), opening
            )
        return wall

    def hole(self, slab: Any, outline: list[Point], z: float, thickness: float) -> None:
        """Through a slab, for stairs."""
        void = ifc.root.create_entity(
            self.file, ifc_class="IfcOpeningElement", name="Hole"
        )
        shape = ifc.geometry.add_slab_representation(
            self.file,
            context=self.body,
            depth=thickness + 0.2,
            polyline=[*outline, outline[0]],
        )
        ifc.geometry.assign_representation(
            self.file, product=void, representation=shape
        )
        self._place(void, (0, 0, z - thickness - 0.1))
        ifc.feature.add_feature(self.file, feature=void, element=slab)

    def mesh(
        self,
        kind: str,
        name: str,
        storey: Any,
        vertices: list,
        faces: list,
        material: str,
    ) -> Any:
        shape = ifc.geometry.add_mesh_representation(
            self.file, context=self.body, vertices=[vertices], faces=[faces]
        )
        return self.add(kind, name, storey, shape, material)

    def _opening(
        self,
        wall: Any,
        name: str,
        storey: Any,
        wall_place: tuple[Point, float, float],
        opening: Opening,
    ) -> None:
        (x, y), turn, thickness = wall_place
        what, along, sill, width, height = opening
        at = (
            x + along * np.cos(turn),
            y + along * np.sin(turn),
            storey.Elevation + sill,
        )
        hole = ifc.root.create_entity(
            self.file, ifc_class="IfcOpeningElement", name=f"Opening {name}"
        )
        shape = ifc.geometry.add_wall_representation(
            self.file,
            context=self.body,
            length=width,
            height=height,
            thickness=thickness + 0.4,
            offset=-0.2,
        )
        ifc.geometry.assign_representation(
            self.file, product=hole, representation=shape
        )
        self._place(hole, at, turn)
        ifc.feature.add_feature(self.file, feature=hole, element=wall)

        # the frame is a little inside the wall
        inwards = min(0.12, thickness / 2 - 0.03)
        at = (at[0] - inwards * np.sin(turn), at[1] + inwards * np.cos(turn), at[2])
        make = (
            ifc.geometry.add_door_representation
            if what == "door"
            else ifc.geometry.add_window_representation
        )
        shape = make(
            self.file, context=self.body, overall_width=width, overall_height=height
        )
        kind = "IfcDoor" if what == "door" else "IfcWindow"
        label = f"{kind[3:]} {width:.2f} x {height:.2f}"
        element = self.add(kind, label, storey, shape, None, at, turn)
        element.OverallWidth, element.OverallHeight = width, height
        frame, panel = ("Oak", "Oak") if what == "door" else ("Aluminium", "Glass")
        self._paint_filling(shape, frame, panel)
        ifc.material.assign_material(
            self.file, products=[element], material=self.materials[frame]
        )
        ifc.feature.add_filling(self.file, opening=hole, element=element)

    def _paint_filling(self, shape: Any, frame: str, panel: str) -> None:
        """The thinnest solid of a window is its glass."""
        solids = list(shape.Items)
        depths = [getattr(solid, "Depth", 1.0) for solid in solids]
        for solid, depth in zip(solids, depths, strict=True):
            name = panel if depth == min(depths) else frame
            style = self.file.create_entity(
                "IfcStyledItem", Item=solid, Styles=[self.styles[name]]
            )
            assert style

    def _guid(self, name: str) -> str:
        """The same each time for the same element: what was done to it is found again
        when the building is made anew."""
        count = self._names[name] = self._names.get(name, 0) + 1
        return guid.compress(uuid.uuid5(uuid.NAMESPACE_OID, f"{name}/{count}").hex)

    def _style(
        self, name: str, color: tuple[float, float, float], transparency: float
    ) -> Any:
        style = ifc.style.add_style(self.file, name=name)
        look = {
            "SurfaceColour": dict(
                zip(("Name", "Red", "Green", "Blue"), (None, *color), strict=True)
            ),
            "Transparency": transparency,
        }
        ifc.style.add_surface_style(
            self.file, style=style, ifc_class="IfcSurfaceStyleShading", attributes=look
        )
        return style

    def _properties(self, element: Any, name: str, **values: Any) -> None:
        pset = ifc.pset.add_pset(self.file, product=element, name=name)
        ifc.pset.edit_pset(
            self.file,
            pset=pset,
            properties={k: v for k, v in values.items() if v is not None},
        )

    def _inside(self, whole: Any, part: Any) -> None:
        ifc.aggregate.assign_object(self.file, relating_object=whole, products=[part])

    def _place(self, element: Any, at: Sequence[float], turn: float = 0) -> None:
        matrix = np.eye(4)
        c, s = np.cos(turn), np.sin(turn)
        matrix[:2, :2] = [[c, -s], [s, c]]
        matrix[:3, 3] = at
        ifc.geometry.edit_object_placement(self.file, product=element, matrix=matrix)
