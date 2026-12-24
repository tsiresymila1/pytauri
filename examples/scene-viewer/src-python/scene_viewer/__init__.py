"""Scene Viewer: a 3D model in WebGPU, prepared by Python (pytauri-next example).

Layers: `services` (conversion and video, plain Python), `api` (pytauri commands),
`registry` (the commands), `app` (wiring). The entry point is `app.main`.
"""

from scene_viewer.app import main

__all__ = ["main"]
