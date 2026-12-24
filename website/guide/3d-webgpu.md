# 3D & WebGPU

A 3D app (a model viewer, an architecture walkthrough, a configurator) splits well in
pytauri-next: **the GPU renders in the page, Python prepares the data**. Python has the
3D libraries (trimesh, ifcopenshell, open3d, numpy, ffmpeg); the webview has WebGPU.

The [Scene Viewer example](https://github.com/tsiresymila1/pytauri/tree/main/examples/scene-viewer)
does all of this page: open a model, simplify it in Python, display it with three.js on
WebGPU, and export a camera flythrough as an MP4.

## WebGPU in the webview

| OS | Webview | WebGPU |
|---|---|---|
| Windows 10/11 | WebView2 (Chromium) | yes |
| macOS 26+ | WKWebView | yes |
| older macOS | WKWebView | no: WebGL 2 |
| Linux | WebKitGTK | no: WebGL 2 |

Use a renderer that falls back by itself: three.js `WebGPURenderer` (or Babylon.js)
runs on WebGPU where it exists and on WebGL 2 elsewhere, with the same code.

```ts
import * as THREE from "three/webgpu";

const renderer = new THREE.WebGPURenderer({ canvas, antialias: true });
await renderer.init();
const webgpu = (renderer.backend as { isWebGPUBackend?: boolean }).isWebGPUBackend === true;
```

## Who does what

| In the page (TypeScript) | In Python |
|---|---|
| scene, camera, PBR materials, lights, shadows | import: glTF, OBJ, STL, PLY (trimesh), IFC (ifcopenshell) |
| interaction, timeline, inspector | simplify meshes, LODs, merge, compute normals |
| rendering the frames of a video | encode the video (ffmpeg), thumbnails, project files |

## Geometry: by URL, never as JSON

A 50 MB mesh must not go through a command's JSON. Python writes a `.glb` in the app
cache, returns its **path**, and the page loads it by URL with the asset protocol: the
bytes go straight from the disk to the loader.

```toml
# app.toml
[app.security]
csp = "default-src 'self'; connect-src 'self' ipc: http://ipc.localhost asset: http://asset.localhost; ..."

[app.security.assetProtocol]
enable = true
scope = ["$APPCACHE/scenes/**"]   # only the converted files
```

```python
@commands.command()
def scene_open(body: OpenIn, app_handle: AppHandle) -> SceneInfo:   # `def`: runs in a thread
    out_dir = Path(Manager.path(app_handle).app_cache_dir()) / "scenes"
    return convert.to_glb(Path(body.path), out_dir)                # trimesh: load, simplify, export
```

```ts
import { convertFileSrc } from "pytauri-next";

const info = await api.sceneOpen({ path });
const gltf = await new GLTFLoader().loadAsync(convertFileSrc(info.path));
```

`connect-src` must allow `asset:` (loaders use `fetch`). See [Files & Assets](./files-assets.md).

## Binary data: `bytes`, never base64

Smaller binary payloads (a frame, a texture, a thumbnail) go through a command whose
`body` is `bytes`: the page sends an `ArrayBuffer`, Python gets the raw bytes.

```python
@commands.command()
def export_frame(body: bytes) -> None:   # one JPEG frame
    recorder.write(body)
```

```ts
const jpeg = await new Promise<Blob>((ok) => copy.toBlob((b) => ok(b!), "image/jpeg", 0.92));
await api.exportFrame(await jpeg.arrayBuffer());
```

## Exporting a video

The page renders each frame at a fixed size, copies the canvas **in the same task as the
render** (the frame is gone after), and sends it as JPEG; Python pipes the frames into
ffmpeg (`imageio-ffmpeg` ships the binary), so memory stays flat whatever the length.

```ts
renderer.render(scene, camera);
ctx.drawImage(renderer.domElement, 0, 0); // right after render(): WebGPU and WebGL alike
```

```python
proc = subprocess.Popen(
    [imageio_ffmpeg.get_ffmpeg_exe(), "-f", "image2pipe", "-framerate", "30", "-c:v", "mjpeg",
     "-i", "-", "-c:v", "libx264", "-pix_fmt", "yuv420p", str(out)],
    stdin=subprocess.PIPE,
)
```

macOS suspends the rendering of a hidden window or a locked screen, and the export with it.
Keep it running (macOS 14+):

```toml
# app.toml
[[app.windows]]
backgroundThrottling = "disabled"
```

JPEG frames weigh about twenty times less than raw RGBA, which keeps the IPC fast.

## Heavy computation

Mesh processing blocks: write those commands as plain `def` (worker thread), never
`async def`. For CPU-bound work that holds the GIL for long (decimating millions of
triangles, baking), use a `ProcessPoolExecutor` so the UI stays responsive.

## Limits

Browsers do not expose hardware ray tracing to WebGPU. Real-time rasterization reaches
PBR materials, shadows, ambient occlusion, bloom and HDRI lighting; for photorealistic
stills, bake lightmaps in Python or use a progressive path tracer in compute shaders.
Real-time path tracing like a game engine's is out of reach in a webview.
