"""The materials, exported with the car. The game finds some of them by name."""

import bpy

# fmt: off
# the colours of PyTauri: blue #3776ab, yellow #ffc331
# name: colour (linear), metalness, roughness, other settings
LOOKS = {
    "paint":     ((0.030, 0.150, 0.350), 0.35, 0.36, {"coat": 1.0}),
    "yellow":    ((1.0, 0.546, 0.031), 0.0, 0.35, {"coat": 1.0}),
    "white":     ((0.75, 0.75, 0.74), 0.0, 0.35, {"coat": 1.0}),
    "logo_blue": ((0.038, 0.181, 0.407), 0.0, 0.35, {"coat": 1.0}),
    "glass":     ((0.006, 0.008, 0.010), 0.0, 0.03, {"alpha": 0.42}),
    "lens":      ((0.01, 0.01, 0.01), 0.0, 0.03, {"alpha": 0.10}),
    "gloss":     ((0.008, 0.008, 0.009), 0.0, 0.16, {}),
    "plastic":   ((0.014, 0.014, 0.015), 0.0, 0.62, {}),
    "chrome":    ((0.75, 0.76, 0.78), 1.0, 0.10, {}),
    "steel":     ((0.22, 0.22, 0.23), 0.9, 0.38, {}),
    "alloy":     ((0.33, 0.34, 0.36), 0.95, 0.24, {}),
    "rubber":    ((0.028, 0.028, 0.030), 0.0, 0.8, {}),
    "caliper":   ((0.90, 0.46, 0.02), 0.1, 0.35, {}),
    "leather":   ((0.050, 0.050, 0.054), 0.0, 0.55, {}),
    "cloth":     ((0.022, 0.085, 0.190), 0.0, 0.92, {}),
    "carpet":    ((0.020, 0.020, 0.022), 0.0, 1.0, {}),
    "headliner": ((0.62, 0.60, 0.56), 0.0, 0.95, {}),
    "trim":      ((0.045, 0.170, 0.340), 0.6, 0.30, {}),
    "stitch":    ((1.0, 0.546, 0.031), 0.0, 0.6, {}),
    # drawn by the game: needles, map, reflections
    "dials":     ((0.0, 0.0, 0.0), 0.0, 0.3, {}),
    "screen":    ((0.0, 0.0, 0.0), 0.0, 0.3, {}),
    "mirror_left":   ((0.1, 0.1, 0.1), 0.0, 0.1, {}),
    "mirror_right":  ((0.1, 0.1, 0.1), 0.0, 0.1, {}),
    "mirror_center": ((0.1, 0.1, 0.1), 0.0, 0.1, {}),
    "headlight": ((1.0, 1.0, 1.0), 0.0, 0.3, {"glow": ((0.85, 0.93, 1.0), 4.0)}),
    "taillight": ((0.35, 0.004, 0.003), 0.0, 0.15, {"glow": ((1.0, 0.004, 0.002), 0.45)}),
    "red_lens":  ((0.16, 0.002, 0.002), 0.0, 0.05, {}),
    "suit":      ((0.055, 0.115, 0.215), 0.0, 0.8, {}),
    "belt":      ((0.80, 0.42, 0.02), 0.0, 0.7, {}),
    "skin":      ((0.46, 0.235, 0.150), 0.0, 0.52, {}),
    "helmet":    ((0.62, 0.63, 0.64), 0.0, 0.3, {"coat": 1.0}),
    "plate":     ((0.65, 0.65, 0.62), 0.0, 0.45, {}),
}
# fmt: on


def create() -> dict[str, bpy.types.Material]:
    return {name: _create(name, *look) for name, look in LOOKS.items()}


def _create(
    name: str, color: tuple, metalness: float, roughness: float, more: dict
) -> bpy.types.Material:
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    shader = next(n for n in material.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    shader.inputs["Base Color"].default_value = (*color, 1)
    shader.inputs["Metallic"].default_value = metalness
    shader.inputs["Roughness"].default_value = roughness
    if "coat" in more:
        shader.inputs["Coat Weight"].default_value = more["coat"]
        shader.inputs["Coat Roughness"].default_value = 0.03
    if "alpha" in more:
        shader.inputs["Alpha"].default_value = more["alpha"]
        material.surface_render_method = "BLENDED"
    if "glow" in more:
        glow, strength = more["glow"]
        shader.inputs["Emission Color"].default_value = (*glow, 1)
        shader.inputs["Emission Strength"].default_value = strength
    return material
