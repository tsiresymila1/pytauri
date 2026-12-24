# Describing a building

`make_building` takes one object. Everything that can be worked out is: joints between walls,
elevations, slabs, the hole over a stair, the roof over a storey that sticks out.

## A complete example

```json
{
  "name": "House with a patio",
  "site": { "name": "Lyon", "latitude": 45.76, "longitude": 4.83 },
  "materials": { "White render": { "color": "#efece4" } },
  "storeys": [
    {
      "name": "Ground floor",
      "height": 3.0,
      "footprint": [[0, 0], [12, 0], [12, 8], [0, 8]],
      "outer_material": "White render",
      "openings": [
        { "side": 0, "at": 1.0, "width": 4.0, "height": 2.4, "sill": 0 },
        { "side": 0, "at": 8.6, "width": 1.8, "height": 1.3 },
        { "side": 2, "kind": "door", "at": 5.0, "width": 1.0, "height": 2.15, "sill": 0 },
        { "side": 1, "at": 5.0, "width": 1.4 }
      ],
      "walls": [
        {
          "start": [7.5, 0.15], "end": [7.5, 7.85],
          "openings": [{ "kind": "door", "at": 1.0 }, { "kind": "door", "at": 5.2 }]
        },
        { "start": [7.5, 4.2], "end": [11.85, 4.2] }
      ],
      "stairs": [{ "start": [1.0, 7.1], "direction": 0, "width": 1.0 }],
      "rooms": [
        { "name": "Living room", "outline": [[0.3, 0.3], [7.44, 0.3], [7.44, 7.7], [0.3, 7.7]] }
      ]
    },
    {
      "name": "First floor",
      "height": 2.8,
      "footprint": [[0, 0], [12, 0], [12, 8], [0, 8]],
      "outer_material": "Larch cladding",
      "openings": [{ "side": 0, "at": 2, "width": 1.6 }, { "side": 0, "at": 8, "width": 1.6 }]
    }
  ],
  "roof": { "kind": "gable", "pitch": 35, "material": "Clay tiles" }
}
```

## Rules

- **footprint**: the outer face of the outer walls, counter-clockwise from the south-west
  corner. `side` 0 goes from the first to the second point: the **south** wall of a rectangle;
  1 is east, 2 north, 3 west.
- **at**, in an outer wall: from the corner where the side starts, to the near edge of the
  hole. On side 2 (north) it is counted **from the east**; on side 3 (west) from the north.
- **walls** (inside) are drawn by their middle line. End them on the inner face of an outer
  wall (its thickness, 0.3, halved: 0.15 from the outline is its middle) or on another wall;
  they are cut to fit.
- **sill**: 0 for doors and for windows down to the floor. `at + width` must fit in the wall,
  and `sill + height` under the slab above: storey height less 0.25.
- **stairs**: `start` is the middle of the first step, `direction` where it climbs (0 east, 90
  north). Its length is about `storey height / 0.18 x 0.27`: 4.5 m for 3 m. Keep it clear of
  walls and doors, 0.9 m free at both ends.
- **rooms** are optional outlines of the inside; they give names and areas in the tables.
- **slabs**: terraces, balconies, canopies. `top` is measured from the floor of the storey.
- **roof**: `flat` follows any outline; `gable`, `hip` and `shed` cover the rectangle around
  the last storey, so use `flat` for an L or a U. `null`: none.
- **materials** already known: Lime plaster, Larch cladding, Gypsum board, Concrete, Oak, Clay
  tiles, Aluminium, Glass. Others need a colour; a name with *brick*, *stone*, *wood*,
  *concrete*, *plaster* or *tile* in it also gets the right photo.

## Sizes that look right

| | |
|---|---|
| Storey, floor to floor | 2.7 to 3.0; 3.3 to 4 for shops and offices |
| Outer wall, inner wall | 0.30 to 0.40; 0.10 to 0.15 |
| Door | 0.83 to 0.93 x 2.1; entrance 1.0 x 2.2 |
| Window | sill 0.9, height 1.2 to 1.35; to the floor 2.2 to 2.4 |
| Living room, bedroom | 22 to 35 m², never under 3.5 m wide; 10 to 14 m², 2.8 wide |
| Kitchen, bathroom, WC | 9 to 14; 4 to 7; 1.5 |
| Corridor, stair | 1.0 wide; 0.9 to 1.0 |
| Depth between two façades | 7 to 10 for a house, 12 at most for daylight |
| Pitch | tiles 30 to 45; metal 5 to 20 |

Living rooms to the sun, bathrooms and stairs on the other side. Line windows up from one
storey to the next, and keep to two or three widths. Two materials outside, three at most.

## Changing it

`read_design` gives the paths. `change_building` takes a list:

```json
[
  { "path": "storeys/0/openings/1/width", "value": 2.4 },
  { "path": "storeys/0/walls/-", "value": { "start": [3, 4], "end": [7.5, 4] } },
  { "path": "storeys/1/openings/0" },
  { "path": "roof/pitch", "value": 28 }
]
```

`-` adds to a list; no `value` takes away. Changes are applied in order, so take away from the
end of a list first. Objects, finishes and lamps stay in place.

For a building that was **not** made here (IFC, ArchiCAD), `change_elements` moves, resizes or
hides its elements without touching the file.
