---
name: scene-viewer
description: Design, build, furnish and present buildings in 3D with the Scene Viewer app through its MCP server (`make_building`, `change_building`, `picture`, `add_objects`, `paint`, `sky`, `save`, `save_film`). Use it whenever the user wants a house, villa, apartment block, school, office, extension or room made in 3D from words, a sketch or a program; wants an IFC or ArchiCAD building furnished, lit, painted, put in a street, photographed or filmed; or asks for architectural renders, plans, elevations, a presentation board or a walkthrough film, even if they do not name the app.
---

# Scene Viewer: make buildings, then show them

You work in a desktop app that is **on the user's screen**: they see each step. A building
that you make is a real IFC file, which ArchiCAD, Revit or Blender can open.

If the tools are missing, the server is not connected:

```bash
cd examples/scene-viewer && npm install && uv sync --extra agent
npm run build -- --outDir src-python/scene_viewer/frontend --emptyOutDir
claude mcp add scene-viewer -- uv --directory "$PWD" run --extra agent scene-viewer-mcp
```

Units everywhere: metres; **x to the east, y to the north, z up**; degrees counter-clockwise.

## How to work

1. **Settle the program.** Number of rooms, storeys, size of the land, climate, style. Ask at
   most one question, and only if the answer changes the building; otherwise choose, and say
   what you chose.
2. **Draw the plan first, on paper.** Before any call, write the outline and the rooms with
   their sizes, and check that they add up. Most ugly results come from skipping this.
3. **`make_building` once, complete**: storeys, inner walls with doors, windows, stairs, rooms,
   roof. Read [references/design.md](references/design.md) before the first one.
4. **Look.** The picture that comes back is one side. Also ask `picture` for `northwest`, for
   the `plan` of each storey, and for one inside. Look for: a room without a door or a window,
   a stair that hits a wall, a window cut by an inner wall, a roof that is too heavy.
5. **Correct with `change_building`**, not by making it all again: small changes, then look.
   Do two or three rounds. Never say that it is done from the description alone.
6. **Give it life**, inside and outside, then **present it**. See below.

An error is an instruction: "the window at 4.35 does not fit in 5.00 m" tells what to move.

## Furnish

- Ask `library` once for the names. Give floors their height: `z` is the storey's elevation
  + 0.02. Without `z`, things stand on the highest surface: fine outside, the roof indoors.
- Backs against walls, 0.05 m away. `turn` 0 faces south: a sofa on the south wall that looks
  north has `turn` 180; on the west wall, looking east, 90.
- Leave 0.8 m to walk, 0.45 m between a sofa and its table, 0.75 m behind dining chairs.
- What the library lacks is made of shapes: `shape:box` with a `size` in metres and a
  `finish`. A bed is a mattress of 1.6 x 2.0 x 0.5 with a headboard; a kitchen is a run of
  0.6 deep and 0.9 high.
- Outside: 3 to 7 trees in groups, never in a grid; a hedge at the limit of the land; one or
  two people, for scale. `way` makes them walk.

- `paint` covers a wall on both sides. For brick outside only, choose another inner finish by
  lining the room with a thin `shape:box`, or keep brick to walls that may show it inside.

## Light and pictures

- **Hours** (solar time): 9 to 10 or 15 to 16 for form, 18.5 to 19.5 for warmth, 21.5 to 22
  for lamps inside against a blue sky. Noon is flat. The sun comes from the south in the
  north of the world, and from the north in the south: light the side that is shown.
- **Outside**: the eye at 1.6 to 2, a lens of 28 to 35, from a corner, so that two sides show.
  Stand 1.5 times the length of the building away. Put a tree or a person near the camera.
- **Inside**: stand in a corner, 0.4 m from the walls, z 1.5 over the floor, look at the
  opposite corner a little lower, lens 20 to 24. Have a window in the picture.
- `surroundings` gives a street at once. `lamps_in_rooms` before any picture at night.
- One weather that serves the project: clear by default, rain for reflections in the evening.

## Present

| The user wants | Do |
|---|---|
| a picture | `picture` to choose the view, then `save` to `.jpg`, 3840 x 2160 |
| plans, elevations, quantities | `save` to `.pdf`: an A3 board at a true scale |
| a film | `save_film` with 4 to 6 views, 4 to 6 s each: approach, turn, enter, finish on the best side. Move `hour` by 1 or 2 h in all |
| to go on by themselves | `save` to `.scene`; everything can be undone in the app |
| to use ArchiCAD or Revit | the IFC file: `describe` its storeys and rooms for them |

Give absolute paths, in the user's folders, and say where the files are. Finish with what was
made in two or three sentences, and what you would look at next: orientation, budget, rules
of the place. You are not a substitute for the architect or the engineer: say so when it is
about structure, permits or safety.
