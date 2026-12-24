// Entry point: creates the view and the panels, and opens models. Python reads the files,
// measures them and prepares the geometry: a .glb in the app cache, loaded by URL (no JSON).
import { convertFileSrc } from "pytauri-next";
import { open } from "pytauri-next/dialog";
import { type Building, type OpenScene, Selection } from "./building";
import * as api from "./client/apiClient";
import { DetailsPanel } from "./panels/detailsPanel";
import { LookPanel } from "./panels/lookPanel";
import { PathPanel } from "./panels/pathPanel";
import { PhotoPanel } from "./panels/photoPanel";
import { RecordButton } from "./panels/recordButton";
import { SchedulePanel } from "./panels/schedulePanel";
import { SectionPanel } from "./panels/sectionPanel";
import { SunPanel } from "./panels/sunPanel";
import { TreePanel } from "./panels/treePanel";
import { loadAssets } from "./scene/assets";
import { CameraPath } from "./scene/cameraPath";
import { Measures } from "./scene/measure";
import { Picker } from "./scene/picker";
import { Viewer } from "./scene/viewer";
import "./style.css";
import { byId, status } from "./ui/dom";
import { listenToPointer } from "./ui/pointer";
import { Presentation } from "./ui/presentation";
import { listenToKeys } from "./ui/shortcuts";
import { Tabs } from "./ui/tabs";
import { WalkButton } from "./ui/walkButton";

const MAX_FACES = 300_000;
// .pln and .bpn cannot be read: choosing one tells how to export it from ArchiCAD
const FORMATS = [
  "ifc",
  "udatasmith",
  "pln",
  "bpn",
  "pla",
  "glb",
  "gltf",
  "obj",
  "stl",
  "ply",
  "off",
];
const STEP = 0.2; // metres from the ground up to the floor

async function start() {
  const viewer = new Viewer(byId<HTMLCanvasElement>("view"), await loadAssets());
  byId("backend").textContent = await viewer.start();
  const selection = new Selection();
  const picker = new Picker(viewer);
  const measures = new Measures(picker, byId<SVGSVGElement>("measures"));
  const pointer = listenToPointer(viewer, picker, measures, selection);
  const tabs = new Tabs(byId("tabs"));
  const tree = new TreePanel(viewer, selection);
  const details = new DetailsPanel(selection);
  const schedule = new SchedulePanel();
  const section = new SectionPanel(viewer);
  const sun = new SunPanel(viewer);
  const path = new CameraPath(viewer, sun);
  const video = new PathPanel(viewer, path);
  const photo = new PhotoPanel(viewer);
  const record = new RecordButton(viewer);
  const walk = new WalkButton(viewer, picker);
  const presentation = new Presentation();
  new LookPanel(viewer);
  byId("photo").onclick = () => photo.ask();
  listenToKeys(
    {
      f: () => presentation.set(!presentation.on),
      v: () => walk.set(!walk.on),
      p: () => byId("photo").click(),
      r: () => record.toggle(),
    },
    [pointer, walk, presentation],
    () => selection.set(null),
  );

  selection.onChange((element) => {
    viewer.states.select(element?.id ?? null);
    viewer.redraw();
    if (element) tabs.open("details");
  });

  async function show(scene: OpenScene) {
    status("Loading…");
    const building = scene.building ?? null;
    await viewer.load(convertFileSrc(scene.path), building, building && groundLevel(building));
    pointer.set(false);
    walk.show(building);
    details.open(scene);
    selection.reset(building?.elements ?? []);
    tree.show(building);
    section.show(building);
    path.clear();
    video.refresh();
    byId("title").textContent = building?.name ?? "";
    byId("stats").textContent = describe(scene);
    await Promise.all([schedule.show(building), sun.show(building)]);
    status("");
  }

  async function openFile() {
    const file = await open({ filters: [{ name: "Building or 3D model", extensions: FORMATS }] });
    if (!file) return;
    status("Reading the file in Python…");
    await show(await api.sceneOpen({ path: file, max_faces: MAX_FACES }));
  }

  const run = (task: () => Promise<void>) => task().catch((e) => status(String(e)));
  const openHouse = () => run(async () => show(await api.sceneSample()));
  byId("house").onclick = openHouse;
  byId("city").onclick = () => run(async () => show(await api.sceneDemo()));
  byId("open").onclick = () => run(openFile);
  byId("whole").onclick = () => section.reset();
  await openHouse();

  // for e2e/drive.py, which cannot answer the native dialogs
  const exportVideo = (file: string) => video.export(file);
  const tools = { viewer, picker, selection, section, photo, record, walk, presentation };
  Object.assign(window, { sceneViewer: { exportVideo, ...tools } });
}

/** Under the storey that is closest to zero: others are cellars. `null`: under the whole model. */
function groundLevel({ storeys, elements }: Building): number | null {
  if (!storeys.length || elements.some((e) => e.kind === "Site")) return null; // it has its own ground
  const levels = storeys.map((s) => s.elevation);
  return levels.reduce((a, b) => (Math.abs(b) < Math.abs(a) ? b : a)) - STEP;
}

function describe({ building, faces, faces_before }: OpenScene) {
  const triangles = `${faces.toLocaleString()} triangles`;
  if (building)
    return `${building.elements.length} elements, ${building.rooms.length} rooms, ${triangles}`;
  return faces < faces_before
    ? `${triangles}, simplified from ${faces_before.toLocaleString()}`
    : triangles;
}

start().catch((e) => {
  console.error(e);
  status(`The viewer could not start: ${e instanceof Error ? e.message : e}`);
});
