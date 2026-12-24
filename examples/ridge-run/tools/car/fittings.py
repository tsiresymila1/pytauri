"""What is bolted on the body: wheel arches, grille, mirrors, exhausts, plate."""

from collections.abc import Iterator

import numpy as np
from body import AXLE_HEIGHT, AXLES
from mesh import Mesh, join, keep
from primitives import beam, box, ellipsoid, lathe, mirrored, placed

Part = tuple[str, Mesh]


def parts() -> Iterator[Part]:
    yield "plastic", _both_sides(*(_arch(z) for z in AXLES))
    yield "gloss", join(*_grille())
    yield "paint", _both_sides(ellipsoid((0.185, 0.105, 0.11), (0.90, 0.965, 0.50)))
    yield (
        "gloss",
        _both_sides(beam((0.80, 0.915, 0.52), (0.87, 0.94, 0.50), (0.05, 0.022))),
    )
    yield (
        "chrome",
        _both_sides(ellipsoid((0.15, 0.076, 0.012), (0.90, 0.965, 0.446)), _exhaust()),
    )
    yield "plate", box((0.50, 0.11, 0.008), (0, 0.585, -2.088), 0.003)
    yield (
        "plastic",
        join(
            *(
                beam((x, 0.24, -1.92), (x, 0.33, -2.06), (0.012, 0.10))
                for x in (-0.3, -0.1, 0.1, 0.3)
            )
        ),
    )


def _both_sides(*meshes: Mesh) -> Mesh:
    return join(*meshes, *(mirrored(m) for m in meshes))


def _arch(z: float) -> Mesh:
    """The well behind a wheel, open at the bottom."""
    well = placed(
        lathe([(0.0, 0.50), (0.392, 0.50), (0.392, 0.86)]), (0, AXLE_HEIGHT, z)
    )
    return keep(well, well.vertices[:, 1] - 0.25)


def _grille() -> Iterator[Mesh]:
    """Slats in the mouth, following the curve of the nose."""
    x = np.linspace(-0.54, 0.54, 13)
    z = 2.10 - 0.33 * np.abs(x) ** 2.2
    for y in (0.315, 0.345, 0.375, 0.405):
        for i in range(len(x) - 1):
            yield beam(
                (x[i], y, z[i]), (x[i + 1], y, z[i + 1]), (0.008, 0.03), soft=0.002
            )


def _exhaust() -> Mesh:
    pipe = lathe(
        [(0.030, -0.10), (0.030, 0.06), (0.036, 0.062), (0.038, 0.055), (0.038, -0.10)],
        32,
    )
    v, n = pipe.vertices, pipe.normals
    backwards = [1, 1, -1]  # from the x axis to the tail of the car
    return placed(
        Mesh(v[:, [2, 1, 0]] * backwards, n[:, [2, 1, 0]] * backwards, pipe.faces),
        (0.44, 0.285, -1.93),
    )
