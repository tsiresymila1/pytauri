// Entry point: the view, the panel, and the two ways to open a scene. Python prepares
// the geometry: a .glb in the app cache, loaded by URL (no JSON).
import { convertFileSrc } from "pytauri-next";
import { open } from "pytauri-next/dialog";
import { CameraPath } from "./cameraPath";
import * as api from "./client/apiClient";
import { byId, status } from "./dom";
import { PathPanel } from "./pathPanel";
import "./style.css";
import { Viewer } from "./viewer";

const MAX_FACES = 300_000;
const FORMATS = ["glb", "gltf", "obj", "stl", "ply", "off", "ifc"];

const viewer = new Viewer(byId<HTMLCanvasElement>("view"));
byId("backend").textContent = await viewer.start();
const path = new CameraPath(viewer);
const panel = new PathPanel(viewer, path);

async function show(scene: Awaited<ReturnType<typeof api.sceneDemo>>) {
  status("Loading…");
  await viewer.load(convertFileSrc(scene.path));
  path.clear();
  panel.refresh();
  const { meshes, faces, faces_before } = scene;
  const before = faces < faces_before ? ` (simplified from ${faces_before.toLocaleString()})` : "";
  byId("stats").textContent = `${meshes} meshes · ${faces.toLocaleString()} triangles${before}`;
  status("");
}

async function openDemo() {
  await show(await api.sceneDemo());
}

async function openFile() {
  const file = await open({ filters: [{ name: "3D model", extensions: FORMATS }] });
  if (!file) return;
  status("Preparing the model in Python…");
  await show(await api.sceneOpen({ path: file, max_faces: MAX_FACES }));
}

const run = (task: () => Promise<void>) => task().catch((e) => status(String(e)));
byId("demo").onclick = () => run(openDemo);
byId("open").onclick = () => run(openFile);
await run(openDemo);

// for e2e/drive.py: a script cannot answer the native save dialog
Object.assign(window, { sceneViewer: { exportVideo: (file: string) => panel.export(file) } });
