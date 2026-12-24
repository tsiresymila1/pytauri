// Entry point: opens models, and connects the application to the window. Python reads the
// files, measures them and prepares the geometry: a .glb in the app cache, loaded by URL.
import { convertFileSrc } from "pytauri-next";
import { open } from "pytauri-next/dialog";
import { getCurrentWindow } from "pytauri-next/window";
import { actionsOf, menuAt } from "./actions";
import { App } from "./app";
import type { OpenScene } from "./building";
import * as api from "./client/apiClient";
import { loadAssets } from "./scene/assets";
import { Viewer } from "./scene/viewer";
import "./style/base.css";
import "./style/panels.css";
import "./style/view.css";
import { type Command, IS_MAC, keysOf } from "./ui/commands";
import { byId, status } from "./ui/dom";
import { drawIcons } from "./ui/icons";
import { behaveAsAnApp, listenToDrops, popUp, setAppMenu } from "./ui/native";
import { listenToKeys } from "./ui/shortcuts";
import { Toolbar } from "./ui/toolbar";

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

async function start() {
  behaveAsAnApp();
  drawIcons();
  document.body.classList.toggle("mac", IS_MAC);
  const viewer = new Viewer(byId<HTMLCanvasElement>("view"), await loadAssets());
  viewer.canvas.dataset.api = await viewer.start();
  const app = new App(viewer);

  const run = (task: () => Promise<void>) => void task().catch((e) => status(String(e)));
  const show = async (scene: OpenScene) => {
    await app.show(scene, convertFileSrc(scene.path));
    await getCurrentWindow().setTitle(byId("title").textContent!);
  };
  const openPath = (path: string) =>
    run(async () => {
      status("Reading the file in Python…");
      await show(await api.sceneOpen({ path, max_faces: MAX_FACES }));
    });
  const ask = () =>
    run(async () => {
      const filters = [{ name: "Building or 3D model", extensions: FORMATS }];
      const file = await open({ filters });
      if (file) openPath(file);
    });
  const house = async () => show(await api.sceneSample());

  const { menus, tools, examples } = actionsOf(app, {
    file: ask,
    house: () => run(house),
    city: () => run(async () => show(await api.sceneDemo())),
  });
  connect(
    app,
    menus.flatMap((m) => m.commands).filter((c) => c !== null),
  );
  const toolbar = new Toolbar(tools);
  toolbar.show("select");
  app.onTool = (name) => toolbar.show(name);
  byId("open").onclick = ask;
  byId("examples").onclick = () => popUp(examples);
  app.toolbox.onMenu = (e) => void popUp(menuAt(app, e));
  if (IS_MAC) await setAppMenu("Scene Viewer", menus);
  await listenToDrops(openPath);
  await house();

  Object.assign(window, { sceneViewer: app }); // for e2e/steps.js
}

/** The buttons and the keys of the commands. */
function connect(app: App, commands: Command[]) {
  const { history } = app.editing;
  const modes = [app.toolbox, app.walk, app.presentation];
  listenToKeys(commands, IS_MAC, modes, () => app.deselect());
  for (const command of commands) {
    const button = document.getElementById(command.id);
    if (button && command.keys) button.title = `${command.name} (${keysOf(command)})`;
  }
  byId("undo").onclick = () => history.undo();
  byId("redo").onclick = () => history.redo();
  byId("photo").onclick = () => app.photo.ask();
  byId("whole").onclick = () => app.section.reset();
  app.onHistory = () => {
    byId<HTMLButtonElement>("undo").disabled = !history.canUndo;
    byId<HTMLButtonElement>("redo").disabled = !history.canRedo;
  };
  const sidebar = byId("sidebar");
  sidebar.onclick = () => {
    const tree = byId("tree");
    tree.hidden = !tree.hidden;
    sidebar.ariaPressed = String(!tree.hidden);
  };
}

start().catch((e) => {
  console.error(e);
  status(`The viewer could not start: ${e instanceof Error ? e.message : e}`);
});
