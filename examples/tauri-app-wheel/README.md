<p align="center"><img src="https://pytauri-next.vercel.app/assets/logo.svg" width="96" alt="PyTauri Next logo"></p>

# PyTauri-Wheel+ Vanilla TS

📖 Documentation: <https://pytauri-next.vercel.app/>

`pytauri-wheel` provides precompiled dynamic libraries, so you no longer need a Rust compiler. You can run Tauri applications with just Python.

---

```bash
git clone https://github.com/pytauri/pytauri.git
cd pytauri

# build frontend assets
pnpm install
pnpm -r run build

# activate virtual environment
uv venv
source .venv/bin/activate
# or powershell: .venv\Scripts\Activate.ps1

# This step will compile `pytauri-wheel` locally (requires Rust compiler),
# or you can download the precompiled `pytauri-wheel` from PyPi.
uv pip install --reinstall -e python/pytauri-wheel

cd examples/tauri-app-wheel

# install the example package
uv pip install --reinstall -e ./python
```

## Run in Development Mode

```bash
cd python  # the directory of `pyproject.toml` (or any subdirectory)
pytauri-next dev
```

It runs `pnpm dev` (`beforeDevCommand` in `Tauri.toml`), waits for the Vite dev server
(`devUrl`), then starts the app against it. Frontend changes are applied by Vite HMR;
Python changes are hot reloaded into the running app (`--cold` to restart instead).

## Run in Production Mode

```bash
pnpm build  # build frontend assets
python -m tauri_app_wheel
```

## Build SDist and Wheel

```bash
pnpm build  # build frontend assets
uv build ./python
```
