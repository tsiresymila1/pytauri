"""What the name of a surface says, as ArchiCAD writes it."""

import pytest
from scene_viewer.services.merged import Surface


@pytest.mark.parametrize(
    ("name", "look"),
    [
        ("Paint - Brick Red", "paint"),
        ("Glass - Mirror", "metal"),
        ("Glass - Clear", "glass"),
        ("Ceiling - Tile-60x120", "plaster"),
        ("Roof Tiles - Asphalt Shingle Drop", "slate"),
        ("Roof Tiles - Clay", "tiles"),
        ("Pavement - Asphalt Dark", "concrete"),
        ("Stone - Granite Gray", "granite"),
        ("Stonework - 13", "paving"),
        ("Stone - Dry", "stone"),
        ("Parquet - 02", "parquet"),
        ("Wood - Pine Grained Horizontal", "wood"),
        ("Carpet - 03", "fabric"),
        ("Clay tiles", "tiles"),
        ("Lime plaster", "plaster"),
    ],
)
def test_look(name: str, look: str) -> None:
    assert Surface(name).look == look
