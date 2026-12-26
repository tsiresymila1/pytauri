// Entry point: opens models, and connects the application to the window. Python reads the
// files, measures them and prepares the geometry: a .glb in the app cache, loaded by URL.
import { convertFileSrc } from "pytauri-next";
import { open, save } from "pytauri-next/dialog";
import { getCurrentWindow } from "pytauri-next/window";
import { actionsOf, menuAt } from "./actions";
import { letAgentsIn } from "./agent/agent";
import { App } from "./app";
import type { OpenScene } from "./building";
import * as api from "./client/apiClient";
import { loadAssets } from "./scene/assets";
import { canMove } from "./scene/life";
import { Viewer } from "./scene/viewer";
import { awake, watchFrames } from "./ui/awake";
import { type Command, IS_MAC, keysOf } from "./ui/commands";
import { byId, status } from "./ui/dom";
import { ContextBar } from "./ui/contextBar";
import { fillSliders } from "./ui/fluid";
import { drawIcons } from "./ui/icons";
import { behaveAsAnApp, listenToDrops, popUp, setAppMenu } from "./ui/native";
import { listenToKeys } from "./ui/shortcuts";
import { splash } from "./ui/splash";
import { Toolbar } from "./ui/toolbar";

const MAX_FACES = 300_000;
// .pln and .bpn cannot be read: choosing one tells how to export it from ArchiCAD
const FORMATS = [
  "scene",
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
  watchFrames();
  behaveAsAnApp();
  drawIcons();
  fillSliders();
  document.body.classList.toggle("mac", IS_MAC);
  const assets = await loadAssets((part) =>
    splash.step("Loading the sky and the ground…", part * 0.4),
  );
  splash.step("Starting the graphics…", 0.5);
  const viewer = new Viewer(byId<HTMLCanvasElement>("view"), assets);
  viewer.canvas.dataset.api = await viewer.start();
  const app = new App(viewer);

  const run = (task: () => Promise<void>) => void task().catch((e) => status(String(e)));
  let opening = false;
  /** One building at a time. Something moves on the screen until it is there. */
  const opens = (task: () => Promise<void>) => {
    if (opening) return;
    opening = true;
    document.body.classList.add("opening");
    run(() =>
      task().finally(() => {
        opening = false;
        document.body.classList.remove("opening");
      }),
    );
  };
  const show = async (scene: OpenScene) => {
    await app.show(scene, convertFileSrc(scene.path));
    // on a Mac our bar shows it, and to set it puts the buttons of the window back in the corner
    if (!IS_MAC) await getCurrentWindow().setTitle(byId("title").textContent!);
  };
  const openFile = async (path: string) => {
    status("Reading the file in Python…");
    await show(await api.sceneOpen({ path, max_faces: MAX_FACES }));
  };
  const openPath = (path: string) => opens(() => openFile(path));
  const ask = () =>
    run(async () => {
      const filters = [{ name: "Building or 3D model", extensions: FORMATS }];
      const file = await open({ filters });
      if (file) openPath(file);
    });
  const house = async () => show(await api.sceneSample());

  const fromArchicad = () =>
    opens(async () => {
      status("ArchiCAD is saving its project… this may take a minute.");
      await show(await api.sceneFromArchicad());
    });

  const saveAs = () =>
    run(async () => {
      const name = byId("title").textContent;
      const filters = [{ name: "Scene Viewer project", extensions: ["scene"] }];
      const path = await save({ defaultPath: `${name}.scene`, filters });
      if (!path) return;
      status("Saving…");
      await app.project.saveAs(path);
      status("Saved, with the building inside.");
    });

  const { menus, tools, examples } = actionsOf(app, {
    save: saveAs,
    file: ask,
    archicad: fromArchicad,
    house: () => opens(house),
    city: () => opens(async () => show(await api.sceneDemo())),
  });
  connect(
    app,
    menus.flatMap((m) => m.commands).filter((c) => c !== null),
  );
  const toolbar = new Toolbar(tools);
  toolbar.show("select");
  app.onTool = (name) => toolbar.show(name);
  byId("open").onclick = ask;
  byId("save").onclick = saveAs;
  byId("archicad").onclick = fromArchicad;
  byId("examples").onclick = () => popUp(examples);
  app.toolbox.onMenu = (e) => void popUp(menuAt(app, e));
  if (IS_MAC) await setAppMenu("Scene Viewer", menus);
  await listenToDrops(
    (at) => byId("chat").classList.toggle("over", Boolean(at?.closest("#chat"))),
    (paths, at) => {
      // a building is opened, unless it is given to the agent
      const model = FORMATS.some((end) => paths[0].toLowerCase().endsWith(`.${end}`));
      if (at?.closest("#chat") || (app.chat.open && !model)) app.chat.attach(paths);
      else openPath(paths[0]);
    },
  );
  await letAgentsIn(app, {
    file: openFile,
    archicad: async () => show(await api.sceneFromArchicad()),
    house,
    city: async () => show(await api.sceneDemo()),
  });
  splash.step("Reading the building in Python…", 0.7);
  await show(await api.sceneLast());
  splash.step("Drawing it…", 0.95);
  await viewer.drawn();
  splash.leave();

  const keepFilm = (path: string) => api.filmKeep({ path });
  Object.assign(window, { sceneViewer: app, keepFilm, openFile, awake }); // for e2e/steps.js
}

/** People and cars go where one draws. */
function sendOff(app: App) {
  const { object } = app.editing;
  if (object && canMove(object.kind)) app.toolbox.set("way");
  else status("Only people and cars go somewhere.");
}

/** The buttons and the keys of the commands. */
function connect(app: App, commands: Command[]) {
  const { history } = app.editing;
  const modes = [app.record, app.toolbox, app.walk, app.film, app.presentation];
  const { editing } = app;
  const context = new ContextBar(editing, app.gizmo, [
    { name: "Change the material (B)", icon: "paint", run: () => app.toolbox.set("paint") },
    { name: "Make a copy (D)", icon: "copy", run: () => editing.duplicate() },
    { name: "Give it a way to go", icon: "way", run: () => sendOff(app) },
    { name: "Back to the file", icon: "restore", run: () => editing.restore() },
    { name: "Remove (⌫)", icon: "remove", run: () => editing.remove() },
  ]);
  const gizmos: Command[] = [
    { id: "move", name: "Move", keys: "g", run: () => context.set("translate") },
    { id: "rotate", name: "Turn", keys: "t", run: () => context.set("rotate") },
    { id: "resize", name: "Resize", keys: "s", run: () => app.walk.on || context.set("scale") },
  ];
  listenToKeys([...commands, ...gizmos], IS_MAC, modes, () => app.deselect());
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
}

start().catch((e) => {
  console.error(e);
  splash.fail(`The viewer could not start: ${e instanceof Error ? e.message : e}`);
});
