"""Real hands: a model with its skeleton, closed around the rim of the steering wheel."""

import math
from collections.abc import Iterator
from pathlib import Path

import bpy
import numpy as np
from mesh import Mesh, from_blender, join, mirrored, smooth_normals, to_blender
from primitives import placed
from tubes import tube

MODEL = Path(__file__).parent / "models/right_hand.glb"
RIM = 0.0165  # radius of what they hold
# In the model: fingers along -z, thumb side +y, palm towards -x. On the wheel, the same
# axes put the right hand at three o'clock.
HELD = np.array([0.000, -0.014, -0.036])  # the middle of the rim, in the model
WRIST_JOINT = np.array([0.039, -0.009, 0.066])
LEAN = math.radians(17)  # the wrist is lower than the knuckles

# how much each joint closes, in degrees: knuckle, middle, last
FINGERS = {
    "index-finger": (46, 66, 40),
    "middle-finger": (49, 68, 42),
    "ring-finger": (52, 68, 42),
    "pinky-finger": (56, 64, 40),
}
JOINTS = ("proximal", "intermediate", "distal")

Part = tuple[str, Mesh]


def _lean(points: np.ndarray) -> np.ndarray:
    """Around the rim's own height, from the model to the wheel."""
    c, s = math.cos(LEAN), math.sin(LEAN)
    return points @ np.array([[1, 0, 0], [0, c, s], [0, -s, c]])


WRIST = tuple(_lean((WRIST_JOINT - HELD)[None])[0])  # from the middle of the rim


def hands(grip: float) -> Iterator[Part]:
    """`grip`: from the middle of the wheel to its rim. z comes to the driver."""
    hand = _closed_hand()
    hand = placed(
        Mesh(_lean(hand.vertices - HELD), _lean(hand.normals), hand.faces), (grip, 0, 0)
    )
    yield "skin", join(hand, mirrored(hand))
    wrist, along = (
        np.array(WRIST) + np.array([grip, 0, 0]),
        _lean(np.array([[0.0, 0.0, 1.0]]))[0],
    )
    for look, start, end, wide, thick in (
        ("suit", -0.002, 0.034, 0.0355, 0.0275),
        ("stitch", -0.006, 0.001, 0.0362, 0.0282),
    ):
        cuff = tube(
            [wrist + along * start, wrist + along * end],
            [(wide, thick)] * 2,
            (0, 1, 0),
            24,
        )
        yield look, join(cuff, mirrored(cuff))


def _closed_hand() -> Mesh:
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(MODEL))
    new = [o for o in bpy.data.objects if o not in before]
    skeleton = next(o for o in new if o.type == "ARMATURE")
    skin = next(o for o in new if o.type == "MESH" and o.vertex_groups)
    place = np.array(skin.matrix_world)
    vertices = (
        np.array([v.co for v in skin.data.vertices]) @ place[:3, :3].T + place[:3, 3]
    )
    faces = [tuple(p.vertices) for p in skin.data.polygons]
    weights = np.zeros((len(vertices), len(skin.vertex_groups)))
    for i, v in enumerate(skin.data.vertices):
        for g in v.groups:
            weights[i, g.group] = g.weight
    names = [g.name for g in skin.vertex_groups]
    moves = _pose(
        {
            b.name: np.array(skeleton.matrix_world @ b.head_local)
            for b in skeleton.data.bones
        },
        {b.name: b.parent and b.parent.name for b in skeleton.data.bones},
    )
    for o in new:
        bpy.data.objects.remove(o)

    weights /= weights.sum(1, keepdims=True)
    points = np.hstack([vertices, np.ones((len(vertices), 1))])
    closed = sum(
        weights[:, [k]] * (points @ moves[name].T)[:, :3]
        for k, name in enumerate(names)
    )
    return _smoother(closed, faces)


def _pose(
    heads: dict[str, np.ndarray], parents: dict[str, str | None]
) -> dict[str, np.ndarray]:
    """How each bone moves, from the open hand to the closed one."""
    turns: dict[str, np.ndarray] = {}
    for finger, angles in FINGERS.items():
        for joint, angle in zip(JOINTS, angles, strict=True):
            turns[f"{finger}-phalanx-{joint}"] = _rotation((0, 1, 0), angle)
    # the thumb lies along the rim, on the side of the driver
    turns["thumb-metacarpal"] = _rotation((1, 0, 0), 24) @ _rotation((0, 0, 1), -6)
    turns["thumb-phalanx-proximal"] = _rotation((1, 0, 0), 6)
    turns["thumb-phalanx-distal"] = _rotation((0, 0, 1), 14)

    moves: dict[str, np.ndarray] = {}

    def move(name: str) -> np.ndarray:
        if name not in moves:
            here = np.eye(4)
            turn = turns.get(name, np.eye(3))
            here[:3, :3], here[:3, 3] = turn, heads[name] - turn @ heads[name]
            parent = parents[name]
            moves[name] = (move(parent) if parent else np.eye(4)) @ here
        return moves[name]

    for name in heads:
        move(name)
    return moves


def _rotation(axis: tuple[float, float, float], degrees: float) -> np.ndarray:
    x, y, z = axis
    k = np.array([[0, -z, y], [z, 0, -x], [-y, x, 0]], float)
    a = math.radians(degrees)
    return np.eye(3) + math.sin(a) * k + (1 - math.cos(a)) * k @ k


def _smoother(vertices: np.ndarray, faces: list) -> Mesh:
    obj = to_blender("hand", Mesh(vertices, np.zeros_like(vertices), faces))
    obj.modifiers.new("weld", "WELD").merge_threshold = 1e-5
    smooth = obj.modifiers.new("smooth", "SUBSURF")
    smooth.levels = smooth.render_levels = 1
    mesh = from_blender(obj)
    bpy.data.objects.remove(obj)
    return Mesh(mesh.vertices, smooth_normals(mesh.vertices, mesh.faces), mesh.faces)
