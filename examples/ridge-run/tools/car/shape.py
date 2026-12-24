"""The skin of the car: one smooth surface, before anything is cut in it.

Axes are those of the game: x to the left, y up, z forward; metres. The surface is
drawn by nine lines that run from the tail to the nose, given at each section.
"""

import bpy
import numpy as np
from mesh import Mesh, from_blender, smooth_normals, to_blender

# fmt: off
# z, underside y, sill x, | low side x, y | widest x, y | shoulder x, y
#    | base of the glass x, y | roof rail x, y | centre y
SECTIONS = [
    (-2.03, .34, .66,  .800, .46,  .835, .66,  .815, .86,  .72, .925,  .40, .945, .950),
    (-1.93, .25, .74,  .855, .42,  .885, .64,  .865, .86,  .72, .945,  .44, .965, .970),
    (-1.70, .20, .80,  .890, .40,  .918, .63,  .895, .86,  .72, .955,  .47, .990, 1.005),
    (-1.32, .18, .82,  .905, .40,  .930, .64,  .905, .86,  .73, .955,  .52, 1.090, 1.115),
    (-0.90, .17, .82,  .875, .38,  .905, .62,  .885, .85,  .745, .945,  .565, 1.190, 1.215),
    (-0.40, .17, .82,  .855, .37,  .888, .61,  .870, .84,  .750, .930,  .585, 1.255, 1.285),
    (0.10, .17, .82,  .850, .37,  .882, .60,  .866, .83,  .750, .915,  .580, 1.240, 1.275),
    (0.50, .17, .82,  .855, .37,  .885, .59,  .870, .815, .750, .895,  .600, 1.105, 1.150),
    (0.85, .17, .82,  .870, .38,  .898, .59,  .880, .80,  .745, .870,  .640, .935, .985),
    (1.05, .17, .82,  .885, .38,  .910, .59,  .890, .785, .740, .850,  .520, .885, .905),
    (1.32, .18, .82,  .900, .38,  .920, .58,  .892, .765, .730, .820,  .440, .840, .855),
    (1.65, .19, .79,  .880, .37,  .895, .55,  .862, .715, .690, .755,  .400, .775, .785),
    (1.90, .21, .72,  .820, .35,  .832, .52,  .795, .655, .620, .690,  .360, .705, .712),
    (2.03, .23, .62,  .735, .34,  .745, .50,  .705, .615, .550, .643,  .320, .655, .660),
]
# fmt: on
# past the first and the last section, the surface closes: (z, share of the width)
TAIL = [(-2.10, 0.0), (-2.095, 0.55), (-2.075, 0.93)]
NOSE = [(2.115, 0.86), (2.165, 0.5), (2.175, 0.0)]
SUBDIVISIONS = 3
SHOULDER = 5  # the line that is folded along the sides
FOLD = 0.62  # 0: round, 1: sharp


Sections = list[tuple[float, ...]]
Ends = list[tuple[float, float]]


def _ring(section: tuple[float, ...], width: float = 1.0) -> list[tuple[float, float]]:
    _, bottom, sill, *pairs, top = section
    side = list(zip(pairs[::2], pairs[1::2], strict=True))
    ring = [
        (0.0, bottom),
        (sill * 0.8, bottom),
        (sill, bottom + 0.05),
        *side,
        (0.0, top),
    ]
    return [(x * width, y) for x, y in ring]


def _cage(sections: Sections, tail: Ends, nose: Ends) -> Mesh:
    rows = [(z, _ring(sections[0], w)) for z, w in tail]
    rows += [(s[0], _ring(s)) for s in sections]
    rows += [(z, _ring(sections[-1], w)) for z, w in nose]
    cols = len(rows[0][1])
    vertices = np.array([(x, y, z) for z, ring in rows for x, y in ring])
    quads = [
        (i * cols + j, i * cols + j + 1, (i + 1) * cols + j + 1, (i + 1) * cols + j)
        for i in range(len(rows) - 1)
        for j in range(cols - 1)
    ]
    return Mesh(vertices, np.zeros_like(vertices), quads)


def _fold(obj: bpy.types.Object, first: int, last: int) -> None:
    """Mark the shoulder line, except on the closed ends."""
    cols = len(_ring(SECTIONS[0]))
    crease = obj.data.attributes.new("crease_edge", "FLOAT", "EDGE")
    for edge in obj.data.edges:
        a, b = sorted(edge.vertices)
        if (
            a % cols == b % cols == SHOULDER
            and first <= a // cols
            and b // cols <= last
        ):
            crease.data[edge.index].value = FOLD


def skin(
    subdivisions: int = SUBDIVISIONS,
    sections: Sections = SECTIONS,
    tail: Ends = TAIL,
    nose: Ends = NOSE,
    relief: bool = True,
) -> Mesh:
    """The whole car, both sides, smooth. `relief`: the raised middle of the bonnet."""
    obj = to_blender("skin", _cage(sections, tail, nose))
    _fold(obj, len(tail), len(tail) + len(sections) - 1)
    mirror = obj.modifiers.new("mirror", "MIRROR")
    mirror.use_axis = (True, False, False)
    mirror.merge_threshold = 1e-4
    smooth = obj.modifiers.new("smooth", "SUBSURF")
    smooth.levels = smooth.render_levels = subdivisions
    mesh = from_blender(obj)
    bpy.data.objects.remove(obj)
    if relief:
        mesh.vertices[:, 1] += _bonnet_relief(mesh.vertices)
    return Mesh(mesh.vertices, smooth_normals(mesh.vertices, mesh.faces), mesh.faces)


def _bonnet_relief(p: np.ndarray) -> np.ndarray:
    """A raised middle that narrows towards the nose, between two folds."""

    def ramp(v: np.ndarray, start: float, end: float) -> np.ndarray:
        t = np.clip((v - start) / (end - start), 0, 1)
        return t * t * (3 - 2 * t)

    x, y, z = np.abs(p[:, 0]), p[:, 1], p[:, 2]
    half = 0.20 + 0.26 * ramp(z, 2.05, 1.0)
    top = ramp(y, 0.60, 0.66)
    return (
        0.017
        * ramp(x, half + 0.05, half)
        * ramp(z, 0.92, 1.08)
        * ramp(z, 2.04, 1.85)
        * top
    )
