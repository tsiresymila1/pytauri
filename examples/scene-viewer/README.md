<p align="center"><img src="https://pytauri-next.vercel.app/assets/logo.svg" width="96" alt="PyTauri Next logo"></p>

# Scene Viewer

📖 Documentation: <https://pytauri-next.vercel.app/guide/3d-webgpu>

A [pytauri-next](https://github.com/tsiresymila1/pytauri) example: a 3D model viewer
rendered with **WebGPU** in the system webview, with the geometry prepared by **Python**.

- **Open a model** (glTF/GLB, OBJ, STL, PLY, OFF): Python loads it with
  [trimesh](https://trimesh.org), simplifies meshes above 300 000 triangles and writes a
  `.glb` in the app cache; the page loads it by URL (asset protocol, no JSON)
- **IFC (BIM) files** with `uv sync --extra ifc` ([ifcopenshell](https://ifcopenshell.org), ~150 MB:
  move it to `dependencies` to ship it in the app)
- **Demo scene**: a procedural city block, built in Python
- **Camera path**: add viewpoints, play a smooth flythrough
- **Export MP4**: the page renders each frame (1280×720), sends it as raw JPEG bytes,
  Python encodes the video with ffmpeg (`imageio-ffmpeg`)
- three.js `WebGPURenderer`: WebGPU on Windows and macOS 26+, WebGL 2 elsewhere (the
  badge in the top right says which)

## Run it

```bash
npm install
uv sync
uv run pytauri-next dev
```

## Layout

Follows the [default architecture](https://pytauri-next.vercel.app/skills/pytauri-next/references/architecture.md):

```text
src-python/scene_viewer/
├── app.py              # run(commands)
├── registry.py         # commands = Commands()
├── api/scene.py        # scene_open, scene_demo
├── api/export.py       # export_begin, export_frame (bytes), export_finish
├── services/convert.py # any mesh -> simplified .glb (trimesh)
├── services/demo.py    # the procedural city
├── services/video.py   # JPEG frames -> MP4 (ffmpeg)
└── errors.py
src/
├── main.ts             # open a scene
├── viewer.ts           # three.js: light, camera, model
├── cameraPath.ts       # viewpoints and flythrough
├── videoExport.ts      # frames -> Python
└── pathPanel.ts        # the panel
```

## Test

```bash
uv run pytauri-next test                         # conversion, video, commands
npm run build -- --outDir src-python/scene_viewer/frontend --emptyOutDir
uv run python e2e/drive.py scene_viewer          # the real app: demo scene + 2 s video
uv run pytauri-next build --smoke e2e/drive.py   # the same on the bundled app (macOS)
```

## Going further

- Materials and HDRI lighting: `PMREMGenerator` + an `.hdr` in `public/`
- Large models: LODs computed in Python, `THREE.LOD` in the page
