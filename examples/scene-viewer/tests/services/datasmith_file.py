"""Writes a tiny Datasmith export: walls with a door, in the format of Unreal Engine."""

import struct
from pathlib import Path

import numpy as np
import trimesh

ACTOR = """
<ActorMesh name="{name}" layer="Bearing" label="{label}">
  <mesh name="{mesh}"/><tag value="Archicad.Element.Type.{kind}"/>
  <Transform tx="{x}" ty="{y}" tz="{z}" sx="1" sy="1" sz="1" qx="0" qy="0" qz="{qz}" qw="{qw}"/>
  <children>{children}</children>
</ActorMesh>
<MetaData reference="Actor.{name}">
  <KeyValueProperty name="ID" val="{label}"/>
  <KeyValueProperty name="IFC_Type" val="Ifc{kind}"/>
</MetaData>"""
SCENE = """<DatasmithUnrealScene><Host>ARCHICAD</Host>
<StaticMesh name="wall"><file path="tiny_Assets/wall.udsmesh"/>
  <Material id="0" name="paint"/></StaticMesh>
<StaticMesh name="door"><file path="tiny_Assets/door.udsmesh"/>
  <Material id="0" name="glass"/></StaticMesh>
<UEPbrMaterial name="paint" label="Paint_-_Gray"><Expressions>
  <Color Name="Base_Color" constant="(R=0.214041,G=0.214041,B=0.214041,A=1.0)"/>
</Expressions></UEPbrMaterial>
<UEPbrMaterial name="glass" label="Clear"><Expressions>
  <Scalar Name="Opacity" constant="0.3"/>
</Expressions><Input Name="Opacity" expression="0"/></UEPbrMaterial>
<MetaData reference="Actor.project">
  <KeyValueProperty name="ProjectName" val="Tiny"/>
  <KeyValueProperty name="Latitude" val="-18.9"/>
  <KeyValueProperty name="Longitude" val="47.5"/>
  <KeyValueProperty name="North" val="0"/>
</MetaData>
{actors}</DatasmithUnrealScene>"""


def write(folder: Path) -> Path:
    """Two storeys with a wall each, 4 x 0.2 x 3 m; the first one has a door."""
    assets = folder / "tiny_Assets"
    assets.mkdir()
    (assets / "wall.udsmesh").write_bytes(_mesh((400, 20, 300)))
    (assets / "door.udsmesh").write_bytes(_mesh((100, 10, 200)))
    # its place is in the world, not in the wall
    door = _actor("d1", "DOO_-_001", "Door", "door", (500, 200, 0))
    walls = _actor("w1", "SW_-_001", "Wall", "wall", (500, 200, 0), children=door)
    walls += _actor("w2", "SW_-_002", "Wall", "wall", (0, 0, 300), quarter_turn=True)
    file = folder / "tiny.udatasmith"
    file.write_text(SCENE.format(actors=walls))
    return file


def _actor(
    name: str,
    label: str,
    kind: str,
    mesh: str,
    place: tuple[float, float, float],
    children: str = "",
    quarter_turn: bool = False,
) -> str:
    x, y, z = place
    turn = 0.5**0.5 if quarter_turn else 0
    return ACTOR.format(
        name=name,
        label=label,
        kind=kind,
        mesh=mesh,
        x=x,
        y=y,
        z=z,
        qz=turn,
        qw=0.5**0.5 if quarter_turn else 1,
        children=children,
    )


def _mesh(size: tuple[float, float, float]) -> bytes:
    """A box standing on the ground, as Unreal would write it."""
    box = trimesh.creation.box(size)
    vertices = box.vertices - box.bounds[0] * (0, 0, 1)
    corners = np.array(box.faces, "<i4")[:, ::-1]  # left handed
    count = corners.size
    data = b"".join(
        [
            _text("Vertices"),
            _column("Position ", 1, 1, vertices.astype("<f4")),
            _text("VertexInstances"),
            _column("VertexIndex", 4, 1, corners.reshape(-1, 1)),
            _column("TextureCoordinate", 2, 1, np.zeros((count, 2), "<f4")),
            _text("Triangles"),
            _column("VertexInstanceIndex", 4, 3, np.arange(count, dtype="<i4")),
            _column("PolygonGroupIndex", 4, 1, np.zeros(len(corners), "<i4")),
            _text("PolygonGroups"),
            _text("ImportedMaterialSlotName") + struct.pack("<6I", 6, 1, 1, 1, 1, 1),
            _text("0"),
        ]
    )
    # Kraken keeps data as it is under the header CC 06, by blocks of 256 KB
    return b"header" + struct.pack("<I", len(data)) + b"\xcc\x06" + data


def _text(text: str) -> bytes:
    return struct.pack("<I", len(text) + 1) + text.encode() + b"\0"


def _column(name: str, kind: int, extent: int, values: np.ndarray) -> bytes:
    size = values.itemsize * (values.shape[1] if values.ndim > 1 else 1)
    count = values.nbytes // size
    head = struct.pack("<4I", kind, extent, count // extent, 1)
    return (
        _text(name) + head + struct.pack("<3I", extent, size, count) + values.tobytes()
    )
