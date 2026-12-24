<p align="center"><img src="https://pytauri-next.vercel.app/assets/logo.svg" width="96" alt="PyTauri Next logo"></p>

# Ridge Run

📖 Documentation: <https://pytauri-next.vercel.app/guide/3d-webgpu>

A [pytauri-next](https://github.com/tsiresymila1/pytauri) example: a mountain time trial
rendered with **WebGPU**, where **Python** builds the roads and keeps the records.

- **A million roads**: each number gives its own closed road, terrain and trees, made with
  numpy in under 0.1 s and sent as 250 kB of binary
- **Your ghost**: the best lap of each road is saved in SQLite and drives against you
- Keyboard (by position, so ZQSD works too) or gamepad; engine and tyres are synthesised
- The firs and the mountain are modelled in code, the car by a Python script in Blender
  (`tools/car`); the materials and the sky are
  photographs from [Poly Haven](https://polyhaven.com) (CC0, 5 MB in all)

## Download

[macOS, Windows and Linux](https://github.com/tsiresymila1/pytauri/releases/tag/demo/ridge-run/v0.1.0)

## Run it

```bash
npm install
uv sync
uv run pytauri-next dev
```

## The picture

- physically based materials lit by a photographed HDR sky, which reflects in the paint
- the road shader draws the lines, their wear and the darker tracks of the tyres; the
  ground blends grass, rock and gravel by slope and distance to the road
- firs made of cards that show real branches
- 45 000 tufts of grass placed, sized and bent by the vertex shader: no work for the CPU
- 4x antialiasing, bloom, tone mapping and grading in one WebGPU pipeline

## What keeps it fast

About 5 ms a frame at 1280x720 and 8 ms at 2560x1440 on an M1 Pro, GPU included
(`e2e/drive.py` measures it).

- terrain and firs are cut in tiles, so the ones out of view cost nothing; far tiles use
  firs with fewer branches; everything that repeats is instanced (120 to 210 draw calls)
- one 2048 px shadow map that follows the car
- physics at a fixed 120 Hz with interpolated rendering: same car on every screen
- shaders compiled before the start
- the resolution drops when the GPU is late and comes back when it can (top right corner)

## Layout

```text
src-python/ridge_run/
├── services/track.py    # seed -> road, terrain, trees (numpy)
├── services/records.py  # best lap and ghost
├── api/                 # track_load (bytes), record_get, record_save
└── app.py, registry.py, db.py, errors.py
src/
├── main.ts              # entry point
├── sim/                 # track, car, autopilot: numbers only, no 3D
├── game/                # rules, ghost, controls, sound; game.ts ties it all
├── scene/               # the picture
│   ├── ground/          # terrain, road, grass
│   ├── forest/          # the firs
│   └── view, sky, rails, carModel, chaseCamera, driver, postProcessing...
├── ui/                  # menu, HUD
└── e2e.ts               # hooks of e2e/drive.py
```

## The car

`src/assets/car.glb` (4 MB) is made by a script, not drawn by hand:

```bash
blender --background --python tools/car/build.py               # export the .glb
blender --background --python tools/car/build.py -- pictures/  # and render previews
```

```text
tools/car/
├── shape.py       # the skin: nine lines from the tail to the nose, smoothed
├── outlines.py    # doors, windows, lamps... drawn flat
├── panels.py      # where they are on this car
├── body.py        # cuts the skin along them: gaps, folds, recesses
├── livery.py      # the PyTauri logo on the bonnet, the doors and the boot
├── wheel.py, fittings.py, interior.py
├── driver.py      # the driver; src/scene/driver.ts moves his arms with the wheel
├── materials.py
├── shading.py     # contact shadows, baked in the vertices
├── mesh.py, primitives.py   # cutting and solids
└── preview.py, build.py
```

To change its look, start with the numbers of `SECTIONS` in `shape.py` and the outlines of
`panels.py`.

## Test

```bash
uv run pytauri-next test                         # 25 roads checked, records
npm run build -- --outDir src-python/ridge_run/frontend --emptyOutDir
uv run python e2e/drive.py ridge_run             # the real app: a lap by the autopilot
uv run pytauri-next build --smoke e2e/drive.py   # the same on the bundled app (macOS)
```
