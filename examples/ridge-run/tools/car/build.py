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
import fittings  # noqa: E402
import interior  # noqa: E402
import materials  # noqa: E402
import preview  # noqa: E402
import shading  # noqa: E402
import shape  # noqa: E402
import wheel  # noqa: E402
from mesh import Mesh, join, to_blender  # noqa: E402

OUT = HERE.parents[1] / "src/assets/car.glb"
CLEAR = ("glass", "lens")  # no contact shadow on them


def group(
    name: str, parts: Iterable[tuple[str, Mesh]], looks: dict
) -> bpy.types.Object:
    """An empty object holding one mesh per material: one draw call each."""
    by_look: dict[str, list[Mesh]] = {}
    for look, mesh in parts:
        by_look.setdefault(look, []).append(mesh)
    parent = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(parent)
    for look, meshes in by_look.items():
        to_blender(f"{name}-{look}", join(*meshes), looks[look]).parent = parent
    return parent


def main() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    looks = materials.create()
    skin = shape.skin()
    lining = shape.skin(subdivisions=2)
    groups = [
        group(
            "body",
            [
                *body.parts(skin),
                *fittings.parts(),
                *interior.parts(lining, body.outside_windows(lining.vertices)),
            ],
            looks,
        ),
        group("wheel", wheel.parts(), looks),
        group("caliper", [("caliper", wheel.caliper())], looks),
    ]
    solid = [o for g in groups for o in g.children if not o.name.endswith(CLEAR)]
    shading.bake([o for o in solid if o.parent == groups[0]])
    for g in groups:
        print(g.name, "triangles", sum(len(o.data.polygons) for o in g.children))
    bpy.ops.export_scene.gltf(
        filepath=str(OUT),
        export_animations=False,
        export_vertex_color="ACTIVE",
        export_texcoords=False,
    )
    print(OUT.name, OUT.stat().st_size // 1000, "kB")
    if "--" in sys.argv:
        preview.render(Path(sys.argv[sys.argv.index("--") + 1]), groups[1:], body.AXLES)


main()
