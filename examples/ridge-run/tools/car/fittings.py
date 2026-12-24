"""What is bolted on the body: wheel arches, grille, mirrors, exhausts, plate."""

from collections.abc import Iterator
from itertools import pairwise

import numpy as np
from body import AXLE_HEIGHT, AXLES
from mesh import Mesh, join, keep
from primitives import beam, blade, box, ellipsoid, lathe, mirrored, placed

Part = tuple[str, Mesh]


def parts(skin: Mesh) -> Iterator[Part]:
    yield from _face(skin)
    yield "plastic", _both_sides(*(_arch(z) for z in AXLES))
    yield "gloss", join(*_grille())
    yield "yellow", _both_sides(ellipsoid((0.185, 0.105, 0.11), (0.90, 0.965, 0.50)))
    yield (
        "gloss",
        _both_sides(beam((0.80, 0.915, 0.52), (0.87, 0.94, 0.50), (0.05, 0.022))),
    )
    yield (
        "chrome",
        _both_sides(ellipsoid((0.15, 0.076, 0.012), (0.90, 0.965, 0.446)), _exhaust()),
    )
    # the rear stands on its own under the bumper, between the tyres
    yield "plastic", box((1.18, 0.13, 0.42), (0, 0.425, -1.82), 0.03, tilt=0.16)
    yield "plastic", box((1.10, 0.10, 0.95), (0, 0.33, -1.25), 0.02)
    yield "plate", box((0.50, 0.11, 0.008), (0, 0.585, -2.088), 0.003)
    yield (
        "plastic",
        join(
            *(
                beam((x, 0.38, -1.95), (x, 0.42, -2.07), (0.012, 0.05))
                for x in (-0.3, -0.1, 0.1, 0.3)
            )
        ),
    )


def _face(skin: Mesh) -> Iterator[Part]:
    """The front: lamps, lip, blades in the side vents, wipers."""

    def nose(x: float, y: float, inwards: float = 0.0) -> tuple[float, float, float]:
        return (
            x,
            y,
            _nearest(skin, (0, 1), (x, y), skin.vertices[:, 2] > 1.5) - inwards,
        )

    def top(x: float, z: float, above: float = 0.0) -> tuple[float, float, float]:
        return (x, _nearest(skin, (0, 2), (x, z), skin.vertices[:, 1] > 0.6) + above, z)

    lamps = [
        nose(x, y, 0.024) for x, y in ((0.47, 0.606), (0.565, 0.610), (0.66, 0.616))
    ]
    yield "chrome", _both_sides(*(ellipsoid((0.066, 0.034, 0.02), at) for at in lamps))
    yield (
        "headlight",
        _both_sides(*(ellipsoid((0.034, 0.020, 0.03), at) for at in lamps)),
    )
    yield (
        "gloss",
        _both_sides(
            *(
                beam(
                    nose(0.62, y, 0.012),
                    nose(0.735, y + 0.004, 0.012),
                    (0.01, 0.03),
                    soft=0.003,
                )
                for y in (0.335, 0.385)
            )
        ),
    )
    x = np.linspace(-0.66, 0.66, 25)
    edge = [nose(v, 0.29)[2] for v in x]
    curve = np.polynomial.Polynomial.fit(x**2, edge, 3)(x**2)  # one clean line
    yield (
        "gloss",
        blade(np.stack([x, np.full_like(x, 0.232), curve + 0.022], 1), 0.16, 0.012),
    )
    for start in (0.02, 0.60):  # both rest towards the passenger
        path = [
            top(start - 0.56 * t, 0.925 - 0.07 * t * (1 - t) * 2, 0.012)
            for t in np.linspace(0, 1, 6)
        ]
        yield (
            "plastic",
            join(*(beam(a, b, (0.014, 0.014), soft=0.003) for a, b in pairwise(path))),
        )


def _nearest(
    skin: Mesh, axes: tuple[int, int], at: tuple[float, float], where: np.ndarray
) -> float:
    """The third coordinate of the skin, seen flat, from its closest points."""
    points = skin.vertices[where]
    distance = np.hypot(*(points[:, a] - v for a, v in zip(axes, at, strict=True)))
    closest = np.argsort(distance)[:4]
    weight = 1 / (distance[closest] + 1e-4)
    return float(points[closest, 3 - sum(axes)] @ weight / weight.sum())


def _both_sides(*meshes: Mesh) -> Mesh:
    return join(*meshes, *(mirrored(m) for m in meshes))


def _arch(z: float) -> Mesh:
    """The well behind a wheel, open at the bottom."""
    well = placed(
        lathe([(0.0, 0.50), (0.392, 0.50), (0.392, 0.86)]), (0, AXLE_HEIGHT, z)
    )
    # behind the rear wheel it stops higher, like the body
    v = well.vertices
    behind = np.clip((AXLES[1] - v[:, 2]) / 0.2, 0, 1)
    return keep(well, v[:, 1] - 0.25 - 0.22 * behind)


def _grille() -> Iterator[Mesh]:
    """Slats in the mouth, following the curve of the nose."""
    x = np.linspace(-0.54, 0.54, 13)
    z = 2.12 - 0.33 * np.abs(x) ** 2.2
    for y in (0.315, 0.345, 0.375, 0.405):
        yield blade(np.stack([x, np.full_like(x, y), z], 1), 0.03, 0.008, soft=0)


def _exhaust() -> Mesh:
    pipe = lathe(
        [(0.030, -0.10), (0.030, 0.06), (0.036, 0.062), (0.038, 0.055), (0.038, -0.10)],
        32,
    )
    v, n = pipe.vertices, pipe.normals
    backwards = [1, 1, -1]  # from the x axis to the tail of the car
    return placed(
        Mesh(v[:, [2, 1, 0]] * backwards, n[:, [2, 1, 0]] * backwards, pipe.faces),
        (0.42, 0.425, -1.99),
    )
