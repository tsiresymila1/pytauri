// The 3D view: three.js on WebGPU (WebGL 2 where the webview has no WebGPU).
// Python prepares the geometry (.glb in the app cache, loaded by URL: no JSON) and
// encodes the video from the frames rendered here.
import * as THREE from "three/webgpu";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { RoomEnvironment } from "three/addons/environments/RoomEnvironment.js";
import { convertFileSrc } from "pytauri-next";
import { open, save } from "pytauri-next/dialog";
import { revealItemInDir } from "pytauri-next/opener";
import * as api from "./client/apiClient";
import "./style.css";

const $ = <T extends HTMLElement>(id: string) => document.getElementById(id) as T;
const canvas = $<HTMLCanvasElement>("view");
const status = (text: string) => ($("status").textContent = text);

// --- renderer, scene, camera ---------------------------------------------------

const renderer = new THREE.WebGPURenderer({ canvas, antialias: true });
renderer.setPixelRatio(window.devicePixelRatio);
renderer.shadowMap.enabled = true;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 0.85;
await renderer.init();
const webgpu = (renderer.backend as { isWebGPUBackend?: boolean }).isWebGPUBackend === true;
$("backend").textContent = webgpu ? "WebGPU" : "WebGL 2 (no WebGPU here)";

const scene = new THREE.Scene();
scene.background = new THREE.Color(0xb8c6d4);
scene.fog = new THREE.Fog(0xb8c6d4, 120, 400);
// image-based light: soft ambient and reflections on PBR materials, no file to ship
scene.environment = new THREE.PMREMGenerator(renderer).fromScene(new RoomEnvironment(), 0.04).texture;
scene.environmentIntensity = 0.25;
scene.add(new THREE.HemisphereLight(0xdde8ff, 0x3a3530, 0.5));
const sun = new THREE.DirectionalLight(0xfff2dd, 2.6);
sun.castShadow = true;
sun.shadow.mapSize.set(2048, 2048);
scene.add(sun, sun.target);

const camera = new THREE.PerspectiveCamera(50, 1, 0.1, 2000);
const controls = new OrbitControls(camera, canvas);
controls.enableDamping = true;

let model: THREE.Object3D | null = null;

function frame(object: THREE.Object3D) {
  // camera, sun and shadow box sized to the model
  const box = new THREE.Box3().setFromObject(object);
  const size = box.getSize(new THREE.Vector3()).length() || 1;
  const center = box.getCenter(new THREE.Vector3());
  controls.target.copy(center);
  camera.position.copy(center).add(new THREE.Vector3(0.42, 0.3, 0.55).multiplyScalar(size));
  camera.near = size / 1000;
  camera.far = size * 20;
  camera.updateProjectionMatrix();
  sun.position.copy(center).add(new THREE.Vector3(0.5, 1, 0.3).multiplyScalar(size));
  sun.target.position.copy(center);
  const cam = sun.shadow.camera;
  cam.left = cam.bottom = -size / 2;
  cam.right = cam.top = size / 2;
  cam.far = size * 3;
  sun.shadow.bias = -0.0005;
  sun.shadow.normalBias = size * 0.002; // no shadow acne on flat roofs
  cam.updateProjectionMatrix();
  scene.fog = new THREE.Fog(0xb8c6d4, size * 1.5, size * 6);
}

async function show(info: { path: string; meshes: number; faces: number; faces_before: number }) {
  status("Loading…");
  const gltf = await new GLTFLoader().loadAsync(convertFileSrc(info.path));
  if (model) scene.remove(model);
  model = gltf.scene;
  model.traverse((o) => {
    if ((o as THREE.Mesh).isMesh) o.castShadow = o.receiveShadow = true;
  });
  scene.add(model);
  frame(model);
  keys.length = 0;
  renderKeys();
  const simplified =
    info.faces < info.faces_before ? ` (simplified from ${info.faces_before.toLocaleString()})` : "";
  $("stats").textContent = `${info.meshes} meshes · ${info.faces.toLocaleString()} triangles${simplified}`;
  status("");
}

function resize() {
  const { clientWidth: w, clientHeight: h } = canvas;
  renderer.setSize(w, h, false);
  camera.aspect = w / h;
  camera.updateProjectionMatrix();
}
new ResizeObserver(resize).observe(canvas);

// --- camera path -----------------------------------------------------------------

type Key = { position: THREE.Vector3; target: THREE.Vector3 };
const keys: Key[] = [];
let playStart: number | null = null;

function renderKeys() {
  const list = $("keys");
  list.replaceChildren(
    ...keys.map((_, i) => {
      const li = document.createElement("li");
      const go = document.createElement("button");
      go.textContent = `Viewpoint ${i + 1}`;
      go.onclick = () => {
        camera.position.copy(keys[i].position);
        controls.target.copy(keys[i].target);
      };
      const del = document.createElement("button");
      del.textContent = "×";
      del.setAttribute("aria-label", `Remove viewpoint ${i + 1}`);
      del.onclick = () => {
        keys.splice(i, 1);
        renderKeys();
      };
      li.append(go, del);
      return li;
    }),
  );
  $<HTMLButtonElement>("play").disabled = $<HTMLButtonElement>("export").disabled = keys.length < 2;
}

/** The camera at `t` in [0, 1] along a smooth curve through the viewpoints. */
function pose(t: number) {
  const curve = (pts: THREE.Vector3[]) => new THREE.CatmullRomCurve3(pts, false, "centripetal");
  const eased = t * t * (3 - 2 * t);
  camera.position.copy(curve(keys.map((k) => k.position)).getPoint(eased));
  controls.target.copy(curve(keys.map((k) => k.target)).getPoint(eased));
  camera.lookAt(controls.target);
}

const duration = () => Math.max(1, Number($<HTMLInputElement>("duration").value) || 8);

$("add").onclick = () => {
  keys.push({ position: camera.position.clone(), target: controls.target.clone() });
  renderKeys();
};
$("play").onclick = () => (playStart = performance.now());

function tick() {
  if (playStart !== null) {
    const t = (performance.now() - playStart) / 1000 / duration();
    pose(Math.min(t, 1));
    if (t >= 1) playStart = null;
  } else {
    controls.update();
  }
  renderer.render(scene, camera);
}
renderer.setAnimationLoop(tick);

// --- video export: render each frame here, encode in Python ----------------------

const VIDEO = { width: 1280, height: 720 };

async function exportVideo(path: string, fps: number): Promise<string> {
  const total = Math.round(duration() * fps);
  const copy = Object.assign(document.createElement("canvas"), VIDEO);
  const ctx = copy.getContext("2d")!;
  const bar = $<HTMLProgressElement>("progress");
  renderer.setAnimationLoop(null);
  renderer.setPixelRatio(1);
  renderer.setSize(VIDEO.width, VIDEO.height, false);
  camera.aspect = VIDEO.width / VIDEO.height;
  camera.updateProjectionMatrix();
  bar.hidden = false;
  try {
    await api.exportBegin({ path, fps });
    for (let i = 0; i < total; i++) {
      pose(i / (total - 1));
      renderer.render(scene, camera);
      ctx.drawImage(canvas, 0, 0); // same task as the render: the frame is still there
      const jpeg = await new Promise<Blob>((ok) => copy.toBlob((b) => ok(b!), "image/jpeg", 0.92));
      await api.exportFrame(await jpeg.arrayBuffer()); // raw bytes: no JSON, no base64
      bar.value = (i + 1) / total;
      status(`Frame ${i + 1} / ${total}`);
    }
    const out = await api.exportFinish();
    status("Video saved.");
    return out;
  } finally {
    bar.hidden = true;
    renderer.setPixelRatio(window.devicePixelRatio);
    resize();
    renderer.setAnimationLoop(tick);
  }
}

$("export").onclick = async () => {
  const path = await save({ defaultPath: "flythrough.mp4", filters: [{ name: "MP4 video", extensions: ["mp4"] }] });
  if (!path) return;
  const button = $<HTMLButtonElement>("export");
  button.disabled = true;
  try {
    await revealItemInDir(await exportVideo(path, Number($<HTMLSelectElement>("fps").value)));
  } catch (e) {
    status(`Export failed: ${e}`);
  } finally {
    button.disabled = false;
  }
};

// --- open a scene ------------------------------------------------------------------

const run = (task: () => Promise<void>) => task().catch((e) => status(String(e)));
$("demo").onclick = () => run(async () => show(await api.sceneDemo()));
$("open").onclick = () =>
  run(async () => {
    const path = await open({
      filters: [{ name: "3D model", extensions: ["glb", "gltf", "obj", "stl", "ply", "off", "ifc"] }],
    });
    if (!path) return;
    status("Preparing the model in Python…");
    await show(await api.sceneOpen({ path, max_faces: 300_000 }));
  });

renderKeys();
await show(await api.sceneDemo());
// for e2e/drive.py: a script cannot answer the native save dialog
Object.assign(window, { sceneViewer: { exportVideo } });
