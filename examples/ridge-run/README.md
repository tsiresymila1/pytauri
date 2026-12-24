<p align="center"><img src="https://pytauri-next.vercel.app/assets/logo.svg" width="96" alt="PyTauri Next logo"></p>

# Ridge Run

📖 Documentation: <https://pytauri-next.vercel.app/guide/3d-webgpu>

A [pytauri-next](https://github.com/tsiresymila1/pytauri) example: a mountain time trial
rendered with **WebGPU**, where **Python** builds the roads and keeps the records.

- **A million roads**: each number gives its own closed road, terrain and trees, made with
  numpy in under 0.1 s and sent as 250 kB of binary
- **Your ghost**: the best lap of each road is saved in SQLite and drives against you
- Keyboard (by position, so ZQSD works too) or gamepad; engine and tyres are synthesised
- No model, texture or sound file: everything is generated

## Run it

```bash
npm install
uv sync
uv run pytauri-next dev
```

## What keeps it fast

- physics at a fixed 120 Hz with interpolated rendering: same car on every screen
- terrain, road and rails are one mesh each; trees are instanced per 128 m tile, so tiles
  out of view cost nothing: about 100 draw calls and 150 000 triangles a frame
- one 2048 px shadow map that follows the car
- shaders compiled before the start, no allocation in the physics step
- the resolution drops when the GPU is late and comes back when it can (top right corner)

## Layout

```text
src-python/ridge_run/
├── services/track.py    # seed -> road, terrain, trees (numpy)
├── services/records.py  # best lap and ghost
├── api/                 # track_load (bytes), record_get, record_save
└── app.py, registry.py, db.py, errors.py
src/
├── physics.ts           # the car and the autopilot, no rendering
├── world.ts             # meshes, light
├── track.ts, sound.ts
└── main.ts              # game loop, camera, menu
```

## Test

```bash
uv run pytauri-next test                         # 25 roads checked, records
npm run build -- --outDir src-python/ridge_run/frontend --emptyOutDir
uv run python e2e/drive.py ridge_run             # the real app: a lap by the autopilot
uv run pytauri-next build --smoke e2e/drive.py   # the same on the bundled app (macOS)
```
