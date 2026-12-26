"""What the name of a surface says, as ArchiCAD writes it."""

import pytest
from scene_viewer.services.merged import Surface, joinery


@pytest.mark.parametrize(
    ("name", "look"),
    [
        ("Paint - Brick Red", "paint"),
        ("Glass - Mirror", "chrome"),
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
        ("Grass - Green", "grass"),
        ("Pelouse", "grass"),
        ("Tiles - White Matte 15x15", "ceramic"),
        ("Carrelage - Blanc 60x60", "ceramic"),
        ("Lime plaster", "plaster"),
    ],
)
def test_look(name: str, look: str) -> None:
    assert Surface(name).look == look


def test_the_frame_of_a_window_is_not_made_of_boards() -> None:
    pale = joinery(Surface("Wood - Pine", (0.93, 0.85, 0.72)))
    assert pale.look == "joinery"
    assert pale.color[2] < 0.5  # wood is never white
    dark = joinery(Surface("Wood - Walnut", (0.5, 0.25, 0.0)))
    assert dark.color == (0.5, 0.25, 0.0)
    assert joinery(Surface("Metal - Iron")).look == "metal"
