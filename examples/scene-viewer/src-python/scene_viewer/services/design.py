"""The description of a building to make: what an agent, or a person, writes.

Metres; x to the east, y to the north. A wall is drawn by its middle line. Everything else
is worked out: elevations, joints between walls, slabs, the hole over a stair.
"""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

Point = tuple[float, float]
Length = Annotated[float, Field(gt=0, le=500)]


class Part(BaseModel):
    model_config = ConfigDict(extra="forbid")  # a misspelt word is said, not ignored


class Material(Part):
    color: str = Field(pattern="^#[0-9a-fA-F]{6}$")
    transparency: float = Field(default=0, ge=0, le=1)


class Opening(Part):
    kind: Literal["window", "door"] = "window"
    at: float = Field(
        ge=0, description="from the start of the wall to the near edge of the hole"
    )
    width: Length = 1.2
    height: Length = 1.25
    sill: float = Field(
        default=0.9, ge=0, description="its bottom, from the floor; 0 for a door"
    )

    @model_validator(mode="after")
    def _door(self) -> "Opening":
        if self.kind == "door" and "sill" not in self.model_fields_set:
            self.sill = 0
        if self.kind == "door" and "height" not in self.model_fields_set:
            self.height = 2.1
        return self


class Wall(Part):
    start: Point
    end: Point
    thickness: Length = 0.12
    material: str = "Gypsum board"
    height: Length | None = Field(
        default=None, description="up to the slab above when not given"
    )
    name: str = ""
    openings: list[Opening] = []


class Side(Part):
    """An opening in an outer wall."""

    side: int = Field(
        ge=0, description="0 is the wall from the first to the second point"
    )
    kind: Literal["window", "door"] = "window"
    at: float = Field(ge=0)
    width: Length = 1.2
    height: Length = 1.25
    sill: float = 0.9


class Stair(Part):
    start: Point = Field(description="the middle of the first step")
    direction: float = Field(
        default=0, description="degrees: 0 climbs to the east, 90 to the north"
    )
    width: Length = 1.0
    going: Length = Field(default=0.27, description="the depth of a step")
    material: str = "Oak"


class Column(Part):
    at: Point
    size: Length = 0.3
    material: str = "Concrete"


class Room(Part):
    name: str
    outline: list[Point] = Field(min_length=3)


class Slab(Part):
    """A terrace, a balcony, a canopy."""

    name: str
    outline: list[Point] = Field(min_length=3)
    thickness: Length = 0.2
    top: float = Field(default=0, description="from the floor of the storey")
    material: str = "Concrete"


class Storey(Part):
    name: str
    height: Length = Field(default=3.0, description="from this floor to the next one")
    footprint: list[Point] = Field(
        min_length=3, description="the outer face of the outer walls, counter-clockwise"
    )
    outer_thickness: Length = 0.3
    outer_material: str = "Lime plaster"
    openings: list[Side] = Field(default=[], description="in the outer walls")
    slab: Length = 0.25
    slab_material: str = "Concrete"
    floor_material: str | None = "Oak"
    walls: list[Wall] = Field(default=[], description="inside")
    stairs: list[Stair] = []
    columns: list[Column] = []
    rooms: list[Room] = []
    slabs: list[Slab] = []


class Roof(Part):
    kind: Literal["flat", "gable", "hip", "shed"] = "gable"
    pitch: float = Field(default=35, gt=0, lt=75, description="degrees")
    overhang: float = Field(default=0.5, ge=0, le=5)
    thickness: Length = 0.24
    material: str = "Clay tiles"
    ridge: Literal["x", "y"] | None = Field(
        default=None,
        description="the direction of the ridge; the longest side when not given",
    )
    parapet: float = Field(default=0.4, ge=0, description="around a flat roof")


class Site(Part):
    name: str = "Site"
    latitude: float = Field(default=48.85, ge=-90, le=90)
    longitude: float = Field(default=2.35, ge=-180, le=180)


class Design(Part):
    name: str = Field(min_length=1, max_length=80)
    storeys: list[Storey] = Field(min_length=1, max_length=60)
    roof: Roof | None = Roof()
    site: Site = Site()
    materials: dict[str, Material] = Field(
        default={}, description="colours of the materials that the app does not know"
    )
