<p align="center"><img src="https://pytauri-next.vercel.app/assets/logo.svg" width="96" alt="PyTauri Next logo"></p>

# Ridge Run

📖 Documentation: <https://pytauri-next.vercel.app/guide/3d-webgpu>

A [pytauri-next](https://github.com/tsiresymila1/pytauri) example: a mountain time trial
rendered with **WebGPU**, where **Python** builds the roads and keeps the records.

- **A million roads**: each number gives its own closed road, mountain, forest and town, made
  with numpy in about 0.3 s and sent as 1.3 MB of binary
- **A town** to cross at 50 km/h, with houses, street lamps and pedestrian crossings
- **Traffic**: cars and vans that keep their distance and stop at the red lights. Touch one
  and both feel it; go through a red light and it costs 5 s. Or none, for a time trial
- **From the seat of the driver**: dials that turn, a map of the road, real mirrors, sunlight
  that comes through the windows. Drag the mouse to look around, `Q` and `E` to look aside,
  `B` behind
- **The engine is computed**: Python simulates six cylinders and their exhaust, at eight
  speeds, in 0.2 s; the page glides between these loops with a six-speed gearbox
- Any size of window, down to a phone held upright, with buttons for the fingers
- Five cameras, morning, dusk or night, full screen, and a photo mode (`P`) whose pictures
  Python writes in the Pictures folder
- **Your ghost**: the best lap of each road, with and without traffic, is saved in SQLite and
  drives against you
- Keyboard (by position, so ZQSD works too) or gamepad
- The firs and the mountain are modelled in code, the car by a Python script in Blender
  (`tools/car`); the materials and the sky are
  photographs from [Poly Haven](https://polyhaven.com) (CC0, 5 MB in all)

## Download

[macOS, Windows and Linux](https://github.com/tsiresymila1/pytauri/releases/tag/demo/ridge-run/v0.2.1),
[Android (APK)](https://github.com/tsiresymila1/pytauri/releases/download/demo/ridge-run/v0.2.1/Ridge.Run_0.2.1_aarch64.apk)

## Run it

```bash
npm install
uv sync
uv run pytauri-next dev
```

## On Android

The same app, without a line changed: Python, numpy and SQLite run inside the APK, the
touch controls appear on a touch screen: a wheel under the left thumb (or two arrows, or the
phone tilted), pedals and a handbrake under the right one.

Three difficulties, on a computer too (`src/sim/assist.ts`): on *Easy*, the car follows the road
and brakes for the bends; *Medium* helps a little; *Hard* does nothing. Each has its own records.

`L`, or its button, switches the headlights: off, low beam, high beam. The time of day and the
brightness can be changed during a race, in the pause. *Rival* shows a translucent car that
drives your best lap again.

```bash
uv run pytauri-next android run                # emulator or phone (arm64)
uv run pytauri-next android dev                # the same, with hot reload
```

`src-android/` is the Android project made by `pytauri-next android init`. Where the
WebView has no WebGPU (the emulator), three.js draws with WebGL2.

If it crawls in the emulator, it is probably drawing in software (SwiftShader), the default
without a window. Start it on the computer's GPU: on an M1 Pro, from 2 to 55 frames a second.

```bash
emulator -avd <name> -gpu host
adb shell dumpsys SurfaceFlinger | grep GLES   # must not say SwiftShader
```

## The picture

- physically based materials lit by a photographed HDR sky, which reflects in the paint
- the road shader draws the lines, their wear and the darker tracks of the tyres; the
  ground blends grass, rock and gravel by slope and distance to the road
- firs made of cards that show real branches
- grass bent by the wind in the vertex shader
- 4x antialiasing, a halo around the lights, tone mapping and grading in one WebGPU pipeline

## What keeps it fast

What costs in a webview is the number of objects drawn, more than triangles or pixels: about
70 to 100 draw calls a frame, for 700 000 triangles.

- the parts of the car are merged: colour, metal, roughness and varnish are in the vertices
  (`scene/finish.ts`)
- far firs are pictures, taken once at the start and drawn in a single call
- the shadows of the trees and the houses are only drawn again every 11 metres; the
  vehicles have their own, computed by a small shader
- rock, grass and leaves have no reflections, only the road, the glass and the cars do
- a fixed number of pixels: full screen draws no more than a window
- grass, firs and terrain are cut in tiles: what is far or out of view is not drawn
- the halo of the lamps takes one small pass instead of the dozen of a usual bloom
- each kind of place is drawn once behind the loading screen, so nothing is prepared while
  driving; the mirrors share one small picture, drawn every other frame
- physics at a fixed 120 Hz with interpolated rendering: same car on every screen
- the resolution drops when the GPU is late and comes back when it can (top right corner)

On an M1 Pro it holds 60 frames a second at about 1700x970, with the mirrors on. Another program
that uses the GPU, such as a Blender render, slows it down.

## Layout

```text
src-python/ridge_run/
├── services/track.py    # seed -> road, terrain, trees (numpy)
├── services/town.py     # where the town is, its houses
├── services/engine.py   # the sound of the engine
├── services/records.py  # best lap and ghost
├── api/                 # track_load (bytes), record_get, record_save
└── app.py, registry.py, db.py, errors.py
src/
├── main.ts              # entry point
├── sim/                 # track, car, traffic, lights, shocks: numbers only, no 3D
├── audio/               # engine loops, gearbox, tyres, wind, shocks
├── game/                # rules, settings, controls, photos; game.ts ties it all
├── scene/               # the picture
│   ├── ground/          # terrain, road, grass
│   ├── forest/          # the firs
│   ├── car/             # the player: driver, dials, map, mirrors, light in the cabin
│   ├── town/            # houses, street lamps, traffic lights, signs
│   ├── traffic/         # the other vehicles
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
├── wheel.py, fittings.py, mirrors.py
├── interior.py, dashboard.py, steering.py
├── hands.py       # a real hand (models/, MIT), closed on the steering wheel
├── traffic.py     # the saloon and the van
├── driver.py      # the driver; src/scene/driver.ts moves his arms with the wheel
├── materials.py
├── shading.py     # contact shadows, baked in the vertices
├── mesh.py, primitives.py, tubes.py   # cutting and solids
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
