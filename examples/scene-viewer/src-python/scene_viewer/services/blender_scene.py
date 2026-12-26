"""Run by Blender, not by the app: `blender -b --python blender_scene.py -- job.json`.

Makes a realistic picture of what the page sent: a .glb with the building and all that is
around it, and in the job the camera, the sun, the lamps. Only Blender's own Python is there.
"""

# ruff: noqa: ANN001, ANN201 - the types of Blender are not installed here
import json
import math
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

_HIGH = [0, 5, 15, 30, 60]  # degrees
_SUN = [  # what Blender's own sun gives at these heights, beside its sky: red, green, blue
    (_HIGH, [30, 72, 127, 149, 161]),
    (_HIGH, [9, 37, 94, 122, 139]),
    (_HIGH, [1, 8, 53, 87, 110]),
]
BLUE = 0.36  # how bright the photo of the sky is, on average
LAMP = 1.2  # a bulb of a living room, to compare with this sun
MOON = 0.0011
GREY = 0.3  # what the middle of a picture is: walls are pale
NIGHT = math.radians(-4)  # the sun is lower: only the moon and the lamps
SMALL = 256  # pixels wide: enough to know how much light there is


def main(job: dict) -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    # Blender 5 does not say by itself how far it is
    bpy.app.handlers.render_stats.append(lambda said, *_: print(said, flush=True))
    bpy.ops.import_scene.gltf(filepath=job["glb"])
    photo = None
    for material in bpy.data.materials:
        if material.get("look") == "sky":
            photo = picture_of(material)
        elif "look" in material:
            real(material, white=job["white"], wet=job["weather"] == "rain")
    night = sky(scene, job, photo)
    for lamp in job["lamps"]:
        light(scene, lamp)
    camera(scene, job)
    device(scene)
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.exposure = exposure(scene, job, night) + job["exposure"]
    render = scene.render
    render.resolution_x, render.resolution_y = job["width"], job["height"]
    scene.cycles.samples = job["samples"]
    save(scene, "JPEG", job["out"])


def there(point: list) -> Vector:
    """The page has y up, Blender z."""
    x, y, z = point
    return Vector((x, -z, y))


# --- materials


def picture_of(material):
    nodes = material.node_tree.nodes
    return next((n.image for n in nodes if n.type == "TEX_IMAGE"), None)


def real(material: bpy.types.Material, *, white: bool, wet: bool) -> None:
    """From what the page says of it: its colour, its photo and how it shines."""
    photo = picture_of(material)
    tree = material.node_tree
    tree.nodes.clear()
    out = tree.nodes.new("ShaderNodeOutputMaterial")
    own = [*material["own"], 1]
    if material["glass"]:
        tree.links.new(pane(tree, own, material["frosted"]), out.inputs["Surface"])
        return
    shader = tree.nodes.new("ShaderNodeBsdfPrincipled")
    tree.links.new(shader.outputs["BSDF"], out.inputs["Surface"])
    rough = material["roughness"] * (0.5 if wet and material["look"] == "ground" else 1)
    shader.inputs["Roughness"].default_value = rough
    shader.inputs["Metallic"].default_value = material["metalness"]
    if white:
        shader.inputs["Base Color"].default_value = (0.8, 0.8, 0.8, 1)
        return
    if photo is None:
        shader.inputs["Base Color"].default_value = own
        grain(tree, shader)
        return
    picture = tree.nodes.new("ShaderNodeTexImage")
    picture.image = photo
    neutral = multiply(tree, picture.outputs["Color"], [*material["neutral"], 1])
    softer = mix(tree, material["strength"], (1, 1, 1, 1), neutral)
    coloured = multiply(tree, softer, own)
    if material["look"] == "ground":  # the photo comes back every few metres
        coloured = multiply(tree, coloured, patches(tree))
    tree.links.new(coloured, shader.inputs["Base Color"])
    relief = tree.nodes.new("ShaderNodeBump")
    relief.inputs["Strength"].default_value = 0.35
    relief.inputs["Distance"].default_value = 0.012
    tree.links.new(picture.outputs["Color"], relief.inputs["Height"])
    tree.links.new(relief.outputs["Normal"], shader.inputs["Normal"])


def grain(tree, shader) -> None:
    """No painted wall is perfectly flat."""
    place = tree.nodes.new("ShaderNodeNewGeometry")
    noise = tree.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 90
    relief = tree.nodes.new("ShaderNodeBump")
    relief.inputs["Strength"].default_value = 0.06
    relief.inputs["Distance"].default_value = 0.004
    tree.links.new(place.outputs["Position"], noise.inputs["Vector"])
    tree.links.new(noise.outputs[0], relief.inputs["Height"])
    tree.links.new(relief.outputs["Normal"], shader.inputs["Normal"])


def pane(tree, own, frosted: bool):
    """A window: the sun goes through, and it reflects what is in front of it. `frosted`: a
    floor or a lamp of glass, that is seen too."""
    through = tree.nodes.new("ShaderNodeBsdfTransparent")
    through.inputs["Color"].default_value = [0.65 + 0.35 * v for v in own[:3]] + [1]
    if frosted:
        matt = tree.nodes.new("ShaderNodeBsdfDiffuse")
        matt.inputs["Color"].default_value = own
        some = tree.nodes.new("ShaderNodeMixShader")
        some.inputs[0].default_value = 0.35
        tree.links.new(through.outputs[0], some.inputs[1])
        tree.links.new(matt.outputs[0], some.inputs[2])
        through = some
    mirror = tree.nodes.new("ShaderNodeBsdfGlossy")
    mirror.inputs["Roughness"].default_value = 0.01
    fresnel = tree.nodes.new("ShaderNodeFresnel")
    fresnel.inputs["IOR"].default_value = 1.45
    seen = tree.nodes.new("ShaderNodeLightPath")
    amount = tree.nodes.new("ShaderNodeMath")
    amount.operation = "MULTIPLY"
    tree.links.new(fresnel.outputs[0], amount.inputs[0])
    tree.links.new(seen.outputs["Is Camera Ray"], amount.inputs[1])
    both = tree.nodes.new("ShaderNodeMixShader")
    tree.links.new(amount.outputs[0], both.inputs[0])
    tree.links.new(through.outputs[0], both.inputs[1])
    tree.links.new(mirror.outputs[0], both.inputs[2])
    return both.outputs[0]


def mix(tree, share, first, second, kind="MIX"):
    node = tree.nodes.new("ShaderNodeMixRGB")  # the same in Blender 4 and 5
    node.blend_type = kind
    for socket, value in zip(node.inputs, (share, first, second), strict=False):
        if hasattr(value, "node"):
            tree.links.new(value, socket)
        else:
            socket.default_value = value
    return node.outputs[0]


def multiply(tree, first, second):
    return mix(tree, 1, first, second, "MULTIPLY")


def patches(tree):
    place = tree.nodes.new("ShaderNodeNewGeometry")
    noise = tree.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 0.13
    noise.inputs["Detail"].default_value = 5
    ramp = tree.nodes.new("ShaderNodeValToRGB")
    low, high = ramp.color_ramp.elements
    low.position, low.color = 0.3, (0.55, 0.55, 0.5, 1)
    high.position, high.color = 0.7, (1, 1, 1, 1)
    tree.links.new(place.outputs["Position"], noise.inputs["Vector"])
    tree.links.new(noise.outputs[0], ramp.inputs[0])
    return ramp.outputs[0]


# --- light


def sky(scene, job: dict, photo) -> bool:
    """The sun where the page has it. Says if it is night. What lights the scene is the sky
    that Blender computes; what is seen of it, in the windows too, is the photo."""
    towards = there(job["sun"]).normalized()
    up = math.asin(towards.z)
    night = up < NIGHT
    clouds = job["clouds"]
    world = scene.world = bpy.data.worlds.new("Sky")
    world.use_nodes = True
    tree = world.node_tree
    behind = next(n for n in tree.nodes if n.type == "BACKGROUND")
    if night:
        glow = MOON * 0.8
        lights = (0.25 * glow, 0.45 * glow, glow, 1)
        seen = multiply(tree, photo_of(tree, photo), (0.2 * glow, 0.4 * glow, glow, 1))
        seen = mix(tree, 1 - clouds, seen, stars(tree), "ADD")
        sun(
            scene, Vector((-0.45, -0.5, 0.75)), [MOON * v for v in (0.6, 0.75, 1)], 0.01
        )
    else:
        node = tree.nodes.new("ShaderNodeTexSky")
        for kind in ("MULTIPLE_SCATTERING", "NISHITA"):  # Blender 5, Blender 4
            try:
                node.sky_type = kind
                break
            except TypeError:
                continue
        node.sun_disc = False
        node.sun_elevation = max(up, math.radians(-2))
        node.sun_rotation = math.atan2(towards.x, towards.y)
        degrees = math.degrees(up)
        level = float(
            np.interp(degrees, [-4, 5, 15, 30, 60], [0.3, 1.6, 2.9, 3.8, 4.7])
        )
        lights = mix(tree, clouds, node.outputs[0], (level, level, level * 1.05, 1))
        warm = float(np.interp(degrees, [0, 12], [0.62, 1]))
        bright = 1.5 * level / BLUE
        tint = (bright, bright * (0.6 + 0.4 * warm), bright * warm, 1)
        grey = level * (1 - 0.35 * clouds)
        seen = multiply(tree, photo_of(tree, photo), tint)
        seen = mix(tree, clouds, seen, (grey, grey * 1.02, grey * 1.05, 1))
        if up > 0:
            colour = [float(np.interp(degrees, *_SUN[c])) for c in range(3)]
            left = 1 - 0.95 * clouds
            sun(scene, towards, [v * left for v in colour], 0.0093 + 0.3 * clouds)
    ray = tree.nodes.new("ShaderNodeLightPath")
    looked = tree.nodes.new("ShaderNodeMath")
    looked.operation = "MAXIMUM"
    tree.links.new(ray.outputs["Is Camera Ray"], looked.inputs[0])
    tree.links.new(ray.outputs["Is Glossy Ray"], looked.inputs[1])
    tree.links.new(mix(tree, looked.outputs[0], lights, seen), behind.inputs["Color"])
    return night


def photo_of(tree, photo):
    node = tree.nodes.new("ShaderNodeTexEnvironment")
    node.image = photo
    return node.outputs[0]


def stars(tree):
    way = tree.nodes.new("ShaderNodeTexCoord")
    cells = tree.nodes.new("ShaderNodeTexVoronoi")
    cells.inputs["Scale"].default_value = 60
    near = tree.nodes.new("ShaderNodeValToRGB")
    first, last = near.color_ramp.elements
    first.position, first.color = 0, (MOON * 14, MOON * 15, MOON * 16, 1)
    last.position, last.color = 0.035, (0, 0, 0, 1)
    tree.links.new(way.outputs["Generated"], cells.inputs["Vector"])
    tree.links.new(cells.outputs["Distance"], near.inputs[0])
    return near.outputs[0]


def sun(scene, towards: Vector, colour, wide: float) -> None:
    lamp = bpy.data.lights.new("Sun", "SUN")
    strength = max(*colour, 1e-9)
    lamp.energy, lamp.color, lamp.angle = strength, [c / strength for c in colour], wide
    placed = bpy.data.objects.new("Sun", lamp)
    placed.rotation_euler = towards.to_track_quat("Z", "Y").to_euler()
    scene.collection.objects.link(placed)


def light(scene, lamp: dict) -> None:
    kind = "SPOT" if lamp["spot"] else "POINT"
    made = bpy.data.lights.new("Lamp", kind)
    made.energy = LAMP * lamp["power"] * (0.5 if lamp["spot"] else 1)
    made.color = lamp["color"]
    made.shadow_soft_size = 0.06
    if lamp["spot"]:
        made.spot_size, made.spot_blend = math.radians(85), 0.4
    placed = bpy.data.objects.new("Lamp", made)
    placed.location = there(lamp["position"])
    scene.collection.objects.link(placed)


# --- the picture


def camera(scene, job: dict) -> None:
    lens = bpy.data.cameras.new("Camera")
    lens.sensor_fit = "VERTICAL"
    lens.angle = math.radians(job["fov"])
    lens.clip_start, lens.clip_end = 0.05, 3000
    placed = bpy.data.objects.new("Camera", lens)
    placed.location = there(job["from"])
    way = there(job["to"]) - placed.location
    placed.rotation_euler = way.to_track_quat("-Z", "Y").to_euler()
    scene.collection.objects.link(placed)
    scene.camera = placed


def device(scene) -> None:
    scene.render.engine = "CYCLES"
    own = scene.cycles
    own.use_denoising = True
    own.use_adaptive_sampling = True
    own.adaptive_threshold = 0.02
    own.sample_clamp_indirect = 10
    own.caustics_reflective = own.caustics_refractive = False
    own.max_bounces, own.transparent_max_bounces = 10, 24
    preferences = bpy.context.preferences.addons["cycles"].preferences
    for kind in ("METAL", "OPTIX", "CUDA", "HIP", "ONEAPI"):
        try:
            preferences.compute_device_type = kind
            preferences.get_devices()
        except (TypeError, RuntimeError):
            continue
        cards = [d for d in preferences.devices if d.type == kind]
        for card in cards:
            card.use = True
        if cards:
            own.device = "GPU"
            return


def exposure(scene, job: dict, night: bool) -> float:
    """In stops: what a camera does by itself, from a small picture."""
    scene.render.resolution_x = SMALL
    scene.render.resolution_y = max(1, round(SMALL * job["height"] / job["width"]))
    scene.cycles.samples = 24
    small = Path(job["out"]).with_suffix(".exr")
    save(scene, "OPEN_EXR", str(small))
    pixels = np.array(bpy.data.images.load(str(small)).pixels[:]).reshape(-1, 4)
    small.unlink()
    seen = np.clip(pixels[:, :3] @ (0.2126, 0.7152, 0.0722), 1e-6, None)
    middle = float(np.exp(np.log(seen).mean()))
    stops = math.log2(GREY / middle)
    # what is bright in the picture stays readable
    bright = math.log2(9 / float(np.percentile(seen, 97)))
    stops = min(stops, bright + 1.2)
    return stops - 2 if night else stops


def save(scene, kind: str, path: str) -> None:
    settings = scene.render.image_settings
    settings.file_format = kind
    if kind == "JPEG":
        settings.quality = 93
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    main(json.loads(Path(sys.argv[sys.argv.index("--") + 1]).read_text("utf-8")))
