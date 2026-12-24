<p align="center"><img src="https://pytauri-next.vercel.app/assets/logo.svg" width="96" alt="PyTauri Next logo"></p>

# Scene Viewer

📖 Documentation: <https://pytauri-next.vercel.app/guide/3d-webgpu>

A [pytauri-next](https://github.com/tsiresymila1/pytauri) example: a viewer for architects.
**Python** opens the building and measures it, **WebGPU** shows it.

- **Open an IFC file** (BIM: ArchiCAD, Revit, Allplan...), a **Datasmith export**
  (`.udatasmith`: ArchiCAD), or glTF, OBJ, STL, PLY, OFF
- **Put trees, people, furniture and cars** around it, or your own models
- **Change its materials** with a click, on one element or everywhere
- **Find, select, hide** by storey and kind, or in the view; read the properties of the file
- **Schedule**: count, area and volume of each material, and the rooms, saved as CSV
- **Cuts and floor plans**, with the cut walls filled, and **distances**
- **Sun study**: the real sun of any day at the place of the building
- **Visit on foot**: up the stairs, through the doors, not through the walls
- **Photos** up to 4K, **films** of what you do, and flights through viewpoints while the sun
  goes from one hour to another
- **Look**: lens, exposure, white model, full screen

What you add is kept for each building, apart from its file, and can be undone.

| Key | | Key | |
|---|---|---|---|
| V | select, move objects | W | walk: arrows or W A S D, Shift to run |
| O, H, Z | turn, slide, zoom with a drag | F | full screen |
| M | measure | P, R | photo, record |
| B | paint | D, ⌫ | duplicate, remove an object |
| 0 | whole building | Escape | leave, one thing at a time |

With Command (Control elsewhere): O opens, Z undoes, A selects all, D deselects. A right
click shows what can be done there; a double click comes closer.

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

## Why Python

| What | With |
|---|---|
| read IFC files, their properties and their shapes | `ifcopenshell` |
| read Datasmith exports | the standard library, `numpy`, `pyooz` (optional) |
| areas, volumes, closed shapes or not | `numpy` |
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
- the page draws only when something changes; a still building costs nothing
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
│   ├── merged.py           # one mesh per material
│   ├── quantities.py       # areas, schedule, CSV
│   ├── solids.py           # volumes: is a shape closed?
│   ├── sun.py              # position of the sun
│   ├── convert.py, demo.py # other files, the sample city
│   ├── project.py          # what was added to a building
│   └── photo.py, video.py  # a picture to a file, JPEG frames -> MP4
├── data/house.ifc          # made by tools/sample_house.py
└── app.py, registry.py, errors.py
src/
├── main.ts, app.ts         # the window; the parts of the application
├── actions.ts, editing.ts  # menus and keys; objects and materials, with undo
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
