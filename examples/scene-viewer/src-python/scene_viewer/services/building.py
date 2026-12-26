"""A building, whatever file it comes from."""

from pydantic import BaseModel


class Element(BaseModel):
    id: int  # its place in the list; the vertices of its shape carry it
    guid: str
    name: str
    kind: str  # "Wall", "Window"...
    storey: str
    material: str
    area: float  # m2: one side of a wall, the top of a slab, the opening of a window
    volume: float | None  # m3; None: its shape is not closed


class Storey(BaseModel):
    name: str
    elevation: float  # metres


class Room(BaseModel):
    name: str
    storey: str
    area: float
    height: float  # 0: only the sky is above
    perimeter: float = 0
    length: float = 0  # and `width`: of the smallest rectangle around it
    width: float = 0
    at: tuple[float, float, float] | None = None  # in it, on its floor
    outside: bool = False  # a balcony, a terrace: not in the total
    lights: list[tuple[float, float, float]] = []  # where lamps go, under its ceiling
    measured: bool = False  # from the walls: the file does not list its rooms


class Issue(BaseModel):
    """Something to look at: see `checks`."""

    problem: str  # the same words for the same problem
    what: str
    storey: str
    guids: list[str] = []
    at: tuple[float, float, float] | None = None


class Site(BaseModel):
    name: str
    latitude: float  # degrees
    longitude: float
    north: float  # degrees from the y axis of the model to the north, clockwise


class Building(BaseModel):
    name: str
    storeys: list[Storey]
    elements: list[Element]
    rooms: list[Room]
    site: Site | None
    issues: list[Issue] = []


class PropertyGroup(BaseModel):
    name: str
    values: dict[str, str]
