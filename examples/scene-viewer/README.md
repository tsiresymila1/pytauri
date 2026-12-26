<p align="center"><img src="https://pytauri-next.vercel.app/assets/logo.svg" width="96" alt="PyTauri Next logo"></p>

# Scene Viewer

📖 Documentation: <https://pytauri-next.vercel.app/guide/3d-webgpu>

A [pytauri-next](https://github.com/tsiresymila1/pytauri) example: a viewer for architects.
**Python** opens the building and measures it, **WebGPU** shows it.

- **Open an IFC file** (BIM: ArchiCAD, Revit, Allplan...), a **Datasmith export**
  (`.udatasmith`: ArchiCAD), or glTF, OBJ, STL, PLY, OFF
- **Change the building**: move, turn, resize, copy or remove its elements, with handles or
  numbers; give them other materials
- **Add to it**: trees, people, furniture, cars, simple shapes, or your own models
- **Light it**: bulbs and spots where you want, or one in every room at once
- **Weather and night**: clouds, fog, rain that wets, snow that settles, stars and the moon
- **Sun study**: the real sun of any day at the place of the building
- **Visit on foot**: up the stairs, through the doors, not through the walls
- **Plants by the brush**, in rows, and a **street with neighbours**, passers-by and cars
- **Presentation board**: an A3 PDF with plans, elevations and a section at a true scale
- **An AI agent** can make whole buildings in the window, see below
- **Record** what you do, or make a **film** from a line of viewpoints, each with its hour;
  **photos** up to 4K
- **Film a visit**: ask the agent. In by the entrance, through the doors, up the stairs, and a
  look around each room. `quick` makes it some times faster, and the film is in the chat
- **Find, select, hide** by storey and kind; read the properties written in the file
- **A list of what to check**, in *Schedule*: doors that are too low, elements that are there
  twice, floors of glass, rooms without a name, a door or a window. A click shows each one. Only
  the shapes are measured, no building code is applied, and the file is never changed
- **Realistic pictures**: *Render* gives the view to the [Blender](https://www.blender.org) of
  this computer (4.2 or later, free), with its sun, lamps and street, and shows what it makes
- **Schedule**: count, area and volume of each material, and the rooms, saved as CSV
- **Cuts and floor plans**, with the cut walls filled, and **distances**

The app opens on the building that you had the last time. Its file never changes. What you do is
kept for each building and can be
undone. *Save as* writes a `.scene` file with the building inside, to open elsewhere.
Areas and volumes stay those of the file, also for the elements that you resize.

| Key | | Key | |
|---|---|---|---|
| V | select, move objects | W | walk: arrows or W A S D, Shift to run |
| G, T, S | move, turn, resize; Shift for steps | F | full screen |
| O, H, Z | turn, slide, zoom the view | P, R, K | photo, record, film |
| M, B | measure, paint | D, ⌫ | copy, remove |
| 0 | whole building | Escape | leave, one thing at a time |

With Command (Control elsewhere): O opens, S saves as, Z undoes, A selects all. A right click
shows what can be done there; a double click comes closer,
puts a slider back, or, on the sky and the lawn, enlarges the window and puts it back.

The house that opens at the start is a real IFC file, written by `tools/sample_house.py`.

## From ArchiCAD

Only ArchiCAD can read its own `.pln` and `.bpn` files. There, use *File > Save as...*:

| | IFC (`.ifc`) | Datasmith (`.udatasmith`) |
|---|---|---|
| storeys, rooms | written in the file | no rooms; storeys are the heights where many walls start |
| materials | colours, with a photo chosen by their name | the textures of the project |
| properties | all | ID, layer, classification, some IFC attributes |

Keep the `_Assets` folder beside the `.udatasmith` file: the shapes are in it. Reading them
needs a decompressor, which is an extra:

```bash
uv sync --extra datasmith
```

It is [pyooz](https://pypi.org/project/pyooz/), under the **GPLv3**, and `pytauri-next build`
does not put extras in the app. To distribute an app that reads Datasmith, move `pyooz` to
`dependencies`; the app is then under the terms of the GPLv3 too.

Datasmith was tried with exports of ArchiCAD 28, not with those of other programs.

### Straight from ArchiCAD

The *ArchiCAD* button shows the project that is open there, and later its latest changes: what
you added around it stays. It needs the free
[Tapir](https://github.com/ENZYME-APD/tapir-archicad-automation) add-on, which saves the
project as IFC; the project itself is not changed.

A project without zones has no rooms in its IFC. They are then measured between the walls, with
the texts of the plans as names: *SALON* and *CUISINE* in one open space are parted at the
narrowest passage. Balconies and terraces are measured on their slab, when a text names them.

## With an AI agent

### In the app

The *Agent* panel is a chat with **Claude Code**, **Codex** or **OpenCode**: the one that is
installed on your computer, with your account and its models.

- the answer comes as it is written, with each step and the pictures that the agent takes. Click
  on one to enlarge or save it
- attach files of any type, with the paper clip, by dropping them or by pasting: the agent reads
  pictures, PDF, Word, Excel, PowerPoint, OpenDocument and text files, and opens 3D models
- `/` lists the skills that you installed for this agent, `@` the parts of the building. What is
  selected in the view is told too: "make this wall taller"
- Escape or the square stops it. What you write meanwhile is sent after
- conversations are kept, and go on where they stopped

The skill and the MCP server of the app are given for the time of the chat: there is nothing to
install, and the settings of the agent do not change. It gets the tools of the app and nothing
else: no terminal, none of your other MCP servers, and no files besides those that you attach,
those of your skills, and those that these tools open and save. A skill that needs a terminal
does not work here.

### From the agent

The app has an MCP server: an agent such as Claude Code describes a building, the app makes it
as a real IFC file and sends back pictures, the agent corrects it, furnishes it, lights it, and
saves photos, films or a PDF. You see everything in the window, and can undo it.

```bash
uv sync
npm run build -- --outDir src-python/scene_viewer/frontend --emptyOutDir
claude    # in this folder: .mcp.json has the server. It opens the app when needed
```

> Make a house of 120 m2 on two storeys for a family of four near Lyon, with a terrace to the
> south. Furnish the living room, and give me three photos and the plans.

From another folder: `claude mcp add scene-viewer -- uv --directory <this folder> run
scene-viewer-mcp`. The skill [`scene-viewer`](../../skills/scene-viewer/SKILL.md) teaches
an agent how to work with it, and what makes a good plan and a good picture.

Its 40 tools do what you can do with the mouse: make and change buildings, furnish, paint, light,
cut, hide, select, measure, walk, take pictures from all sides, record, save photos, films, PDF
and quantities. `uv run python e2e/tools.py` uses them all on the real app.

The app only listens on this computer, and wants a secret that is new each time it starts, in a
file that only you can read.

## Why Python

| What | With |
|---|---|
| read IFC files, their properties and their shapes | `ifcopenshell` |
| read Datasmith exports | the standard library, `numpy`, `pyooz` (optional) |
| areas, volumes, closed shapes or not | `numpy` |
| buildings from a description | `ifcopenshell`, `pydantic` |
| the board | `fpdf2` |
| other 3D files, and lighter meshes | `trimesh`, `fast-simplification` |
| the video | `ffmpeg` |

## How far to trust the quantities

They are measured on the shapes, since what files declare is often missing. Compared with the
quantities that ArchiCAD wrote in the public
[FZK-Haus](https://www.ifcwiki.org/index.php?title=KIT_IFC_Examples) model:

- volumes of the walls, slabs and beams, areas of the slabs: the same, for every element
- areas of the walls: 4 % more for half of them, 12 % at most, because the largest side is measured here
- round windows: the square around them

A volume is left out when a shape is not closed, which is frequent for furniture. Curved walls
are measured by flat pieces: their area is too small. Check before you order anything.

## Run it

```bash
npm install
uv sync
uv run pytauri-next dev
```

On Linux ARM, `ifcopenshell` needs glibc 2.38 (Ubuntu 24.04 or later).

## What keeps it fast

- the elements are merged by material: 215 elements are 27 draw calls. Each vertex holds the
  number of its element, and a small texture says which ones are hidden or selected
- the page draws only when something changes. Once all is still, the picture is refined: the
  light that bounces between surfaces and the reflections are averaged over 40 pictures, then
  nothing is drawn any more. This needs WebGPU
- lamps have no shadow maps: each one knows the box of its room, and lights nothing outside
  it. In a room that is not a box, the light stops a little early or late
- the panels float: opening one does not resize the view
- while the view moves, a computer that cannot follow draws fewer pixels; once still, all of
  them are back. A drag and the wheel go by the distance of what is under the pointer
- the shapes are read on all the cores, then kept in the app cache

## Layout

```text
src-python/scene_viewer/
├── api/                    # commands: scene, building, project, export
├── services/
│   ├── building.py         # a building, whatever file it comes from
│   ├── ifc.py, ifc_data.py # IFC: the shapes; storeys, properties, place
│   ├── datasmith.py        # Datasmith: elements, storeys, properties
│   ├── datasmith_xml.py    #   the scene file: places, materials
│   ├── udsmesh.py          #   the shapes, in the format of Unreal
│   ├── design.py, maker.py # a description -> a building; joints.py, roofs.py, ifc_writer.py
│   ├── archicad.py         # the project that is open in ArchiCAD
│   ├── board.py            # the PDF
│   ├── merged.py           # one mesh per material
│   ├── checks.py           # what an architect should look at
│   ├── realistic.py        # pictures by Blender, that runs blender_scene.txt
│   ├── quantities.py       # areas, schedule, CSV
│   ├── solids.py           # volumes: is a shape closed?
│   ├── sun.py              # position of the sun
│   ├── convert.py, demo.py # other files, the sample city
│   ├── project.py          # what was changed in a building; .scene files
│   └── photo.py, video.py  # a picture to a file, JPEG frames -> MP4
├── agent/                  # the MCP server, and where its requests come in
├── data/house.ifc          # made by tools/sample_house.py
└── app.py, registry.py, errors.py
src/
├── main.ts, app.ts         # the window; the parts of the application
├── actions.ts              # menus and keys
├── editing.ts, painting.ts # what changes the building, with undo
├── agent/                  # what an agent can do in the page
├── tools/                  # what the left button does: select, measure, paint, place
├── scene/                  # the 3D: viewer, materials, section, walk, recorder...
├── panels/                 # elements, materials, objects, sun, media...
└── ui/                     # native menus, keys, toolbar, icons
```

## Test

```bash
uv run pytauri-next test                         # quantities, sun, conversion, video
npm run build -- --outDir src-python/scene_viewer/frontend --emptyOutDir
uv run python e2e/drive.py scene_viewer          # the real app: select, measure, cut, walk, film
uv run pytauri-next build --smoke e2e/drive.py   # the same on the bundled app (macOS)
```

Credits: [src/assets](src/assets/README.md).
