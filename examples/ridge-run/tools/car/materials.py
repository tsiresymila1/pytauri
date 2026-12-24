"""The materials, exported with the car. The game finds some of them by name."""

import bpy

# fmt: off
# name: colour (linear), metalness, roughness, other settings
LOOKS = {
    "paint":     ((0.012, 0.075, 0.26), 0.35, 0.38, {"coat": 1.0}),
    "glass":     ((0.006, 0.008, 0.010), 0.0, 0.03, {"alpha": 0.62}),
    "lens":      ((0.01, 0.01, 0.01), 0.0, 0.03, {"alpha": 0.10}),
    "gloss":     ((0.008, 0.008, 0.009), 0.0, 0.16, {}),
    "plastic":   ((0.014, 0.014, 0.015), 0.0, 0.62, {}),
    "chrome":    ((0.75, 0.76, 0.78), 1.0, 0.10, {}),
    "steel":     ((0.22, 0.22, 0.23), 0.9, 0.38, {}),
    "alloy":     ((0.33, 0.34, 0.36), 0.95, 0.24, {}),
    "rubber":    ((0.012, 0.012, 0.013), 0.0, 0.88, {}),
    "caliper":   ((0.55, 0.20, 0.01), 0.1, 0.35, {}),
    "fabric":    ((0.022, 0.022, 0.025), 0.0, 0.9, {}),
    "headlight": ((1.0, 1.0, 1.0), 0.0, 0.3, {"glow": ((0.85, 0.93, 1.0), 4.0)}),
    "taillight": ((0.35, 0.004, 0.003), 0.0, 0.15, {"glow": ((1.0, 0.004, 0.002), 0.45)}),
    "red_lens":  ((0.16, 0.002, 0.002), 0.0, 0.05, {}),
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
