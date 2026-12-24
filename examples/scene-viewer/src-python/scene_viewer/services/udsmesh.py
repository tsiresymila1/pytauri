"""Reads `.udsmesh`: the shapes of a Datasmith export, in the format of Unreal Engine.

The file is a short header then a block compressed by Oodle. Inside, Unreal wrote its
"mesh description": tables ("Vertices", "Triangles"...) whose columns say their own name,
type and size. Only the columns that a drawing needs are read here.
"""

import re
import struct
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from numpy.typing import NDArray

from scene_viewer.errors import SceneError

OODLE = re.compile(rb"[\x8c\xcc]\x06")
"""How a Kraken block starts; the second one is for data that is not compressed."""
MOST = 1 << 30  # bytes: what a mesh can take once decompressed
COLUMN = struct.Struct("<IIII")  # type, values per row, rows, channels
CHANNEL = struct.Struct("<III")  # values per row, size of a value, number of values
MISSING = (
    "reading Datasmith files needs a decompressor that is not installed: "
    "run `uv sync --extra datasmith`"
)


@dataclass
class Shape:
    triangles: NDArray[np.float32]  # (n, 3, 3), centimetres
    uvs: NDArray[np.float32]  # (n, 3, 2)
    slots: list[str]  # the materials, by the name of their slot
    slot: NDArray[np.int32]  # (n,): the material of each triangle


def read(path: Path) -> Shape:
    data = _decompressed(path)
    try:
        return _shape(data)
    except (ValueError, IndexError, struct.error):
        raise SceneError(f"{path.name} is not a mesh this version can read") from None


def _decompressed(path: Path) -> bytes:
    try:
        import ooz  # noqa: PLC0415 - an extra, see pyproject.toml
    except ImportError:
        raise SceneError(MISSING) from None
    packed = path.read_bytes()
    start = OODLE.search(packed)
    if start is None or start.start() < 4:
        raise SceneError(f"{path.name} is not a Datasmith mesh")
    (size,) = struct.unpack_from("<I", packed, start.start() - 4)
    if size > MOST:
        raise SceneError(f"{path.name} is damaged")
    try:
        return ooz.decompress(packed[start.start() :], size)
    except Exception:  # the decompressor has its own errors
        raise SceneError(f"{path.name} is damaged") from None


def _shape(data: bytes) -> Shape:
    # the space is in the format
    positions = _column(data, "Vertices", "Position ", "<f4", 3)
    vertex = _column(data, "VertexInstances", "VertexIndex", "<i4", 1).ravel()
    uvs = _column(data, "VertexInstances", "TextureCoordinate", "<f4", 2)
    corners = _column(data, "Triangles", "VertexInstanceIndex", "<i4", 3)
    group = _column(data, "Triangles", "PolygonGroupIndex", "<i4", 1).ravel()
    return Shape(
        triangles=positions[vertex[corners]],
        uvs=uvs[corners],
        slots=_slots(data),
        slot=group,
    )


def _column(
    data: bytes, table: str, name: str, kind: str, width: int
) -> NDArray[np.generic]:
    """The first channel of a column, as rows of `width` values."""
    at = _after(data, name, _after(data, table))
    _, _, rows, channels = COLUMN.unpack_from(data, at)
    if channels == 0:
        raise ValueError(name)
    at += COLUMN.size
    _, size, count = CHANNEL.unpack_from(data, at)
    values = np.frombuffer(
        data, kind, count * size // np.dtype(kind).itemsize, at + CHANNEL.size
    )
    return values.reshape(rows, width)


def _slots(data: bytes) -> list[str]:
    at = _after(data, "ImportedMaterialSlotName", _after(data, "PolygonGroups"))
    _, _, rows, _ = COLUMN.unpack_from(data, at)
    at += COLUMN.size + 8  # texts have no size: values per row, then their number
    names = []
    for _ in range(rows):
        (length,) = struct.unpack_from("<I", data, at)
        names.append(data[at + 4 : at + 3 + length].decode("latin-1"))
        at += 4 + length
    return names


def _after(data: bytes, text: str, start: int = 0) -> int:
    """Where the text ends: Unreal writes its length, itself, then a zero."""
    raw = text.encode() + b"\0"
    return data.index(struct.pack("<I", len(raw)) + raw, start) + 4 + len(raw)
