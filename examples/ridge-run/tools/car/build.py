"""Model the car and export it to src/assets/car.glb.

blender --background --python tools/car/build.py            # export
blender --background --python tools/car/build.py -- DIR     # and render pictures in DIR
"""

import sys
from collections.abc import Iterable
from pathlib import Path

import bpy

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))

import body  # noqa: E402
import driver  # noqa: E402
import fittings  # noqa: E402
import interior  # noqa: E402
import materials  # noqa: E402
import preview  # noqa: E402
import shading  # noqa: E402
import shape  # noqa: E402
import traffic  # noqa: E402
import wheel  # noqa: E402
from mesh import Mesh, join, place, to_blender  # noqa: E402

ASSETS = HERE.parents[1] / "src/assets"
CLEAR = ("glass", "lens", "plate")  # no contact shadow on them


def group(
    name: str,
    parts: Iterable[tuple[str, Mesh]],
    looks: dict,
    inside: bpy.types.Object | None = None,
) -> bpy.types.Object:
    """An empty object holding one mesh per material: one draw call each."""
    by_look: dict[str, list[Mesh]] = {}
    for look, mesh in parts:
        by_look.setdefault(look, []).append(mesh)
    empty = bpy.data.objects.new(name, None)
    empty.parent = inside
    bpy.context.collection.objects.link(empty)
    if name in driver.JOINTS:
        place(empty, *driver.JOINTS[name])
    for look, meshes in by_look.items():
        to_blender(f"{name}-{look}", join(*meshes), looks[look]).parent = empty
    return empty


def body_parts() -> Iterable[tuple[str, Mesh]]:
    skin, lining = shape.skin(), shape.skin(subdivisions=2)
    yield from body.parts(skin)
    yield from fittings.parts(skin)
    yield from interior.parts(lining, body.outside_windows(lining.vertices))
    yield from driver.body()


def export(name: str) -> None:
    path = ASSETS / name
    bpy.ops.export_scene.gltf(
        filepath=str(path),
        export_animations=False,
        export_vertex_color="ACTIVE",
        export_texcoords=False,
    )
    print(path.name, path.stat().st_size // 1000, "kB")


def build_traffic() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    looks = materials.create()
    vehicles = [
        group("saloon", traffic.parts(traffic.SALOON), looks),
        group("van", traffic.parts(traffic.VAN), looks),
    ]
    group("wheel", traffic.wheel(), looks)
    shading.bake(
        [p for v in vehicles for p in v.children if not p.name.endswith(CLEAR)]
    )
    export("traffic.glb")


def main() -> None:
    build_traffic()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    looks = materials.create()
    car = group("body", body_parts(), looks)
    group("steering", driver.steering(), looks, car)
    group("helmet", driver.helmet(), looks, car)
    for joint in ("shoulder_left", "shoulder_right"):
        group(joint, [], looks, car)
    group("upper_arm", driver.arm(driver.UPPER_ARM, 0.115, 0.095), looks, car)
    group("forearm", driver.arm(driver.FOREARM, 0.09, 0.07), looks, car)
    group("shadow", [("plastic", shape.skin(subdivisions=1).moved(-0.09))], looks)
    wheels = [
        group("wheel", wheel.parts(), looks),
        group("caliper", [("caliper", wheel.caliper())], looks),
    ]

    shading.bake(
        [o for o in car.children if o.type == "MESH" and not o.name.endswith(CLEAR)]
    )
    export("car.glb")
    if "--" in sys.argv:
        preview.render(Path(sys.argv[sys.argv.index("--") + 1]), wheels, body.AXLES)


main()
