"""Pictures of the car, to judge the shape without starting the game."""

import math
from pathlib import Path

import bpy
from mathutils import Vector

SKY = Path(__file__).parents[2] / "src/assets/sky.hdr"
# name: where the camera is, in the axes of the game
VIEWS = {
    "front": (3.6, 1.35, 5.6),
    "rear": (-3.8, 1.6, -5.4),
    "side": (8.2, 1.0, 0.0),
    "face": (1.1, 0.9, 5.2),
    "driver": (0.36, 1.05, -0.08),
}


def render(
    directory: Path, wheel_groups: list[bpy.types.Object], axles: tuple[float, float]
) -> None:
    _mount(wheel_groups, axles)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 40
    scene.cycles.use_denoising = True
    scene.render.resolution_x, scene.render.resolution_y = 960, 540
    _surroundings(scene)
    camera = bpy.data.objects.new("camera", bpy.data.cameras.new("camera"))
    camera.data.lens = 58
    scene.collection.objects.link(camera)
    scene.camera = camera
    for name, (x, y, z) in VIEWS.items():
        camera.location = (x, -z, y)
        inside = name == "driver"
        camera.data.lens = 24 if inside else 58
        camera.data.clip_start = 0.02
        aim = Vector((0.2, -1.6, 0.55) if inside else (0, 0, 0.55)) - camera.location
        camera.rotation_euler = aim.to_track_quat("-Z", "Y").to_euler()
        scene.render.filepath = str(directory / f"{name}.png")
        bpy.ops.render.render(write_still=True)


def _mount(wheel_groups: list[bpy.types.Object], axles: tuple[float, float]) -> None:
    """Four copies of the wheel; the game does it by itself."""
    for group in wheel_groups:
        for z in axles:
            for side in (1, -1):
                for part in group.children:
                    copy = part.copy()
                    copy.parent = None
                    copy.location = (side * 0.80, -z, 0.33)
                    copy.scale.x = side
                    bpy.context.collection.objects.link(copy)
        for part in group.children:
            part.hide_render = True


def _surroundings(scene: bpy.types.Scene) -> None:
    bpy.ops.mesh.primitive_plane_add(size=60)
    ground = bpy.data.materials.new("ground")
    ground.use_nodes = True
    ground.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (
        0.05,
        0.05,
        0.05,
        1,
    )
    bpy.context.object.data.materials.append(ground)
    scene.world = bpy.data.worlds.new("sky")
    scene.world.use_nodes = True
    nodes = scene.world.node_tree.nodes
    sky = nodes.new("ShaderNodeTexEnvironment")
    sky.image = bpy.data.images.load(str(SKY))
    scene.world.node_tree.links.new(sky.outputs[0], nodes["Background"].inputs[0])
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sun.data.energy, sun.data.angle = 3.0, 0.02
    sun.rotation_euler = (math.radians(50), 0, math.radians(35))
    scene.collection.objects.link(sun)
