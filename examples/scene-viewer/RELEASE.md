# Releasing Scene Viewer

1. Set the version in `pyproject.toml` and `src-python/scene_viewer/app.toml`.
2. `git tag demo/scene-viewer/v0.5.0 && git push fork demo/scene-viewer/v0.5.0`: the workflow
   builds and tests on Linux and Windows, and makes a draft with the notes below.
3. On a Mac: `uv run pytauri-next build --smoke e2e/drive.py`, then add the `.dmg` to the draft.
4. Check, and publish. Never as "latest".

## Release notes

A viewer and a workshop for architects, made with Python and WebGPU.

**New in 0.5**

- **Realistic pictures**: *Render* gives the view to the [Blender](https://www.blender.org) of
  your computer (free, 4.2 or later), with its sun, lamps, street and passers-by, and shows the
  picture that it makes. The agent can do it too. Tried on a Mac only so far
- **What to check**: the *Schedule* starts with a list: doors that are too low or too narrow,
  elements that are there twice, floors of glass, rooms without a name, a door or a window. A
  click shows each one. Shapes are measured, no building code is applied
- **ArchiCAD**: walls and slabs keep a colour on each side, tiles over a floor and a white
  ceiling under it
- Floor tiles and lawns are drawn as such
- Fixed: facades were too dark, with pale marks, when the land is a slab
- Fixed: the app wrote a file in itself, which broke its signature on a Mac

**New in 0.4.1**

- **Visits**: ask the agent to film a visit. The camera walks in by the entrance, through the
  doors and up the stairs, and looks around each room as a person does. It also plays at once in
  the window. The way is found by itself, whatever the building
- The **films** that the agent makes are in the chat, and can be made some times faster
- The app opens on the building that you had the last time
- Fixed: with two windows open, the agent of the chat could work in the other one
- Fixed: a film was spoiled when the window changed its size while it was made
- Pictures of the chat open centred, in their full size

**New in 0.4**

- A chat with the **AI agent** of your computer: Claude Code, Codex or OpenCode, with your own
  account, models and skills. It makes, furnishes, lights and pictures buildings in the window.
  Give it pictures, PDF, office files or a video
- **ArchiCAD**: the window no longer freezes while a project is opened
- **Rooms** that the file does not list are measured between the walls: area, size, perimeter
  and height. With ArchiCAD, the texts of your plans name them
- **Light**: lamps for the size and the use of each room, balconies and terraces included
- Truer colours and materials, by the names of the surfaces of ArchiCAD; sand around the building

**All that it does**

- Open **IFC** buildings (ArchiCAD, Revit, Allplan...) and 3D models, or the project that is
  open in ArchiCAD, in one click. This needs the free
  [Tapir](https://github.com/ENZYME-APD/tapir-archicad-automation) add-on
- Move, resize, copy and remove elements, give them other materials, furnish, plant, light
- Weather, night, sun study; visits on foot; a street with neighbours and passers-by
- Photos up to 4K, films, and a presentation board: a PDF with plans, elevations and a section
  at a true scale, and the quantities

Rooms and quantities are measured on the shapes: check before you order anything. The chat was
tried on macOS only so far.

Not signed: on macOS, right-click the app and choose *Open* the first time; on Windows, *More
info* then *Run anyway*. Linux needs WebKitGTK 4.1.

One thing is only in the [source](https://github.com/tsiresymila1/pytauri/tree/main/examples/scene-viewer):
the reader of **Datasmith** files, whose decompressor is under the GPLv3.
