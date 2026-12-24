"""Pictures of the library, drawn by Blender:

blender -b -P tools/library/thumbnails.py -- src/assets/library
"""

import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

SIZE = 160
folder = Path(sys.argv[sys.argv.index("--") + 1]).resolve()

for file in sorted(folder.glob("*.glb")):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    bpy.ops.import_scene.gltf(filepath=str(file))
    corners = [
        o.matrix_world @ Vector(c)
        for o in scene.objects
        if o.type == "MESH"
        for c in o.bound_box
    ]
    low = Vector(min(c[i] for c in corners) for i in range(3))
    high = Vector(max(c[i] for c in corners) for i in range(3))
    center, size = (low + high) / 2, (high - low).length

    camera = bpy.data.objects.new("camera", bpy.data.cameras.new("camera"))
    camera.data.type = "ORTHO"
    camera.data.ortho_scale = size * 0.86
    camera.location = center + Vector((0.75, -1, 0.5)).normalized() * size * 3
    camera.rotation_euler = (
        (center - camera.location).to_track_quat("-Z", "Y").to_euler()
    )
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sun.data.energy = 3.5
    sun.rotation_euler = (math.radians(48), 0, math.radians(20))
    scene.collection.objects.link(camera)
    scene.collection.objects.link(sun)
    world = bpy.data.worlds.new("world")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = (0.9, 0.95, 1, 1)
    world.node_tree.nodes["Background"].inputs[1].default_value = 0.9

    scene.world, scene.camera = world, camera
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 24
    scene.render.film_transparent = True
    scene.render.resolution_x = scene.render.resolution_y = SIZE
    scene.view_settings.view_transform = "Standard"
    scene.render.image_settings.file_format = "WEBP"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.filepath = str(file.with_suffix(".webp"))
    bpy.ops.render.render(write_still=True)
