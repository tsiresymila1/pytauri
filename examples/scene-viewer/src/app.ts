// The parts of the application, and how they answer each other.
import * as THREE from "three/webgpu";
import { toPage, type Triple } from "./agent/units";
import { type Building, type Issue, type OpenScene, Selection } from "./building";
import { describe, fileName, groundLevel } from "./describe";
import { Editing } from "./editing";
import { Painting } from "./painting";
import { BoardButton } from "./panels/boardButton";
import { Chat } from "./chat/chat";
import { DetailsPanel } from "./panels/detailsPanel";
import { LookPanel } from "./panels/lookPanel";
import { MaterialsPanel } from "./panels/materialsPanel";
import { type Hand, ObjectsPanel } from "./panels/objectsPanel";
import { FilmDock } from "./panels/filmDock";
import { PosePanel } from "./panels/posePanel";
import { PhotoPanel } from "./panels/photoPanel";
import { RenderButton } from "./panels/renderButton";
import { RecordButton } from "./panels/recordButton";
import { SchedulePanel } from "./panels/schedulePanel";
import { SectionPanel } from "./panels/sectionPanel";
import { SunPanel } from "./panels/sunPanel";
import { WeatherPanel } from "./panels/weatherPanel";
import { TreePanel } from "./panels/treePanel";
import { type Parts, Project } from "./project";
import { boxOf } from "./scene/bounds";
import { CameraPath } from "./scene/cameraPath";
import { Measures } from "./scene/measure";
import { Objects } from "./scene/objects";
import { Painter } from "./scene/painter";
import { Picker } from "./scene/picker";
import { placed } from "./scene/placed";
import { lampsOf } from "./scene/lighting";
import { lampPlaces } from "./scene/rooms";
import { isLamp } from "./scene/shapes";
import { Shaper } from "./scene/shaper";
import { neighbourhood } from "./scene/streets";
import type { Viewer } from "./scene/viewer";
import { BrushTool } from "./tools/brushTool";
import { Gizmo } from "./tools/gizmo";
import { Grip } from "./tools/grip";
import { MeasureTool } from "./tools/measureTool";
import { PaintTool } from "./tools/paintTool";
import { PlaceTool } from "./tools/placeTool";
import { SelectTool } from "./tools/select";
import { Toolbox } from "./tools/toolbox";
import { byId, status } from "./ui/dom";
import { WayTool } from "./tools/wayTool";
import { Layout } from "./ui/layout";
import { Presentation } from "./ui/presentation";
import { Tabs } from "./ui/tabs";
import { WalkButton } from "./ui/walkButton";
import { Visibility } from "./visibility";

const FADE = 260; // milliseconds: see `.changing` in layout.css

export type ToolName =
  "select" | "slide" | "turn" | "zoom" | "measure" | "paint" | "place" | "brush" | "way";

export class App {
  readonly viewer: Viewer;
  readonly selection = new Selection();
  readonly visibility: Visibility;
  readonly objects: Objects;
  readonly picker: Picker;
  readonly painter: Painter;
  readonly shaper: Shaper;
  readonly editing: Editing;
  readonly painting: Painting;
  readonly gizmo: Gizmo;
  readonly toolbox: Toolbox<ToolName>;
  readonly tabs = new Tabs(byId("rail"), byId("panel"));
  readonly section: SectionPanel;
  readonly walk: WalkButton;
  readonly presentation = new Presentation();
  readonly photo: PhotoPanel;
  readonly realistic: RenderButton;
  readonly record: RecordButton;
  readonly board: BoardButton;
  readonly film: FilmDock;
  readonly weather: WeatherPanel;
  readonly project: Project;
  readonly measures: Measures;
  readonly chat: Chat;
  building: Building | null = null;
  /** The file that is open. */
  source = "";
  private readonly parts: Parts;
  private readonly place: PlaceTool;
  private readonly brush: BrushTool;
  private readonly path: CameraPath;
  private readonly details: DetailsPanel;
  private readonly tree: TreePanel;
  private readonly schedule = new SchedulePanel();
  readonly sun: SunPanel;
  private readonly layout: Layout;

  constructor(viewer: Viewer) {
    this.viewer = viewer;
    this.visibility = new Visibility(viewer);
    this.shaper = new Shaper(viewer);
    this.objects = new Objects(viewer, (guid) => this.shaper.copy(guid));
    this.picker = new Picker(viewer, this.objects);
    this.painter = new Painter(viewer);
    this.editing = new Editing(this.objects, this.shaper, this.visibility);
    this.painting = new Painting(this.editing.history, this.painter, this.objects);
    this.gizmo = new Gizmo(viewer, this.editing);
    this.details = new DetailsPanel(this.selection);
    this.tree = new TreePanel(this.visibility, this.selection);
    this.section = new SectionPanel(viewer);
    this.schedule.onIssue = (issue) => this.lookInto(issue);
    this.sun = new SunPanel(viewer);
    this.path = new CameraPath(viewer, this.sun);
    this.film = new FilmDock(viewer, this.path);
    this.weather = new WeatherPanel(viewer);
    this.photo = new PhotoPanel(viewer);
    this.realistic = new RenderButton(viewer, this.objects);
    this.record = new RecordButton(viewer);
    this.board = new BoardButton(viewer, () => this.building);
    this.walk = new WalkButton(viewer);
    new LookPanel(viewer, () => this.objects.update());
    new PosePanel(this.editing);
    this.chat = new Chat(this.selection, () => this.building);
    this.layout = new Layout(viewer, this.tabs);
    const { objects, painter, shaper, visibility, path, weather } = this;
    this.parts = { objects, painter, shaper, visibility, path, weather, guids: [] };
    this.project = new Project(this.parts, (e) => status(String(e)));

    const select = new SelectTool(this.picker, this.selection, this.editing, this.gizmo);
    new Grip(viewer, this.picker);
    const measures = (this.measures = new Measures(this.picker, byId<SVGSVGElement>("measures")));
    const paint = new PaintTool(this.picker, this.painter, this.painting);
    this.place = new PlaceTool(this.picker, this.objects, this.editing);
    this.brush = new BrushTool(viewer, this.picker, this.objects, this.editing);
    const way = new WayTool(viewer, this.picker, this.editing);
    way.onDone = () => this.toolbox.set("select");
    this.toolbox = new Toolbox<ToolName>(
      viewer,
      {
        select,
        slide: { cursor: "grab", drag: "slide" },
        turn: { cursor: "move", drag: "turn" },
        zoom: { cursor: "zoom-in", drag: "zoom" },
        measure: new MeasureTool(this.picker, measures),
        paint,
        place: this.place,
        brush: this.brush,
        way,
      },
      "select",
    );
    const materials = new MaterialsPanel(paint, () => this.toolbox.set("paint"));
    new ObjectsPanel((kind, hand) => this.take(kind, hand), this.brush, {
      lamps: () => void this.lightRooms(),
      neighbours: () => void this.surround(),
    });

    viewer.onDraw.push(() => measures.draw());
    select.onOpen = (e) => this.approach(e);
    this.place.onPlaced = (object, more) => {
      if (more) return this.take(object.kind);
      this.toolbox.set("select");
      this.editing.choose(object);
    };
    this.toolbox.onChange = (name) => {
      materials.show(name === "paint");
      this.gizmo.allow(name === "select");
      if (name === "paint") this.tabs.open("materials");
      this.onTool(name);
    };
    this.selection.onChange((elements) => {
      viewer.states.select(elements.map((e) => e.id));
      viewer.redraw();
      this.editing.chooseElements(elements);
      if (elements.length) this.tell();
    });
    let chosen: unknown = null;
    this.editing.onChange(() => {
      const { object } = this.editing;
      if (object && object !== chosen) this.tell();
      chosen = object;
    });
    this.editing.history.onChange = () => {
      this.project.touch();
      this.onHistory();
    };
    this.film.onChange = () => this.project.touch();
    this.film.onOpen = this.presentation.onChange = () => this.layout.update();
    this.weather.onChange = () => this.project.touch();
    this.visibility.onChange(() => this.project.touch());
  }

  /** What was chosen. In the chat, one chooses to speak about it. */
  private tell() {
    if (!["chat", "schedule"].includes(this.tabs.current ?? "")) this.tabs.open("details");
  }

  /** The tool in the hand changed. */
  onTool = (_: ToolName) => {};
  onHistory = () => {};

  async show(scene: OpenScene, url: string) {
    status("Loading…");
    await this.project.close();
    const { classList } = document.body;
    classList.add("changing");
    if (classList.contains("ready")) await new Promise((ok) => setTimeout(ok, FADE));
    try {
      await this.replace(scene, url);
      this.viewer.framing.arrive();
      await this.viewer.drawn();
    } finally {
      classList.remove("changing");
    }
  }

  private async replace(scene: OpenScene, url: string) {
    const building = scene.building ?? null;
    this.building = building;
    this.source = scene.source;
    await this.viewer.load(url, building, building && groundLevel(building));
    const elements = building?.elements ?? [];
    this.toolbox.set(false);
    this.editing.choose(null);
    this.editing.history.clear();
    this.painter.open(elements);
    this.shaper.open(elements);
    this.objects.clear();
    this.parts.guids = elements.map((e) => e.guid);
    this.details.open(scene);
    this.selection.reset(elements);
    this.tree.show(building);
    this.visibility.reset(elements.length);
    this.section.show(building);
    this.walk.show(building);
    byId("title").textContent = building?.name || fileName(scene.source);
    byId("stats").textContent = describe(scene);
    await Promise.all([this.schedule.show(building), this.sun.show(building)]);
    status("");
    await this.project.open(scene.source).catch((e) => status(String(e)));
    this.film.refresh();
    if (this.shaper.all.size) this.objects.settled(); // otherwise the walls are where they were
    this.layout.update();
  }

  /** Something to check: selected, seen from above, with what is over it cut away. */
  lookInto({ guids = [], at, storey }: Issue, slowly = true) {
    const { building, viewer, section } = this;
    const found = building!.elements.filter((e) => guids.includes(e.guid));
    this.deselect();
    this.selection.set(found.map((e) => e.id));
    section.uncut();
    const box = new THREE.Box3();
    if (found.length) box.copy(boxOf(viewer.model, new Set(found.map((e) => e.id))));
    else if (at) box.setFromCenterAndSize(toPage(at as Triple), new THREE.Vector3(4, 2.4, 4));
    else return;
    const floor = building!.storeys.find((s) => s.name === storey)?.elevation ?? box.min.y;
    section.set("height", Math.max(box.max.y + 0.05, floor + 1.2));
    const size = Math.max(6, box.getSize(new THREE.Vector3()).length());
    const center = box.getCenter(new THREE.Vector3());
    const from = new THREE.Vector3(0.35, 1, 0.6).normalize().multiplyScalar(size * 1.5);
    viewer.framing.go(from.add(center), center, slowly);
  }

  selectAll() {
    const all = this.building?.elements.map((e) => e.id) ?? [];
    this.selection.set(all.filter((id) => !this.visibility.hidden.has(id)));
  }

  deselect() {
    this.selection.set([]);
    this.editing.choose(null);
  }

  private take(kind: string, hand: Hand = "one") {
    const tool = hand === "one" ? this.place : this.brush;
    if (hand !== "one") this.brush.stroke = hand;
    this.toolbox.set(hand === "one" ? "place" : "brush");
    status("Loading the object…");
    tool.take(kind).catch((e) => {
      this.toolbox.set("select");
      status(`This object cannot be opened: ${e}`);
    });
  }

  /** The building in a street. */
  async surround() {
    status("Building the street…");
    await this.editing.addAll(neighbourhood(this.viewer));
    status("A street, neighbours and passers-by. One undo takes them all away.");
  }

  /** Lamps in each room, for its size and its use; none twice. */
  async lightRooms() {
    const known = lampsOf(this.building?.rooms ?? []);
    const floors = this.building?.storeys.map((s) => s.elevation) ?? [];
    const { box } = this.viewer;
    // without a list of rooms: wherever the walls close
    const found = () =>
      lampPlaces(this.viewer, floors.length ? floors : [box.min.y]).map((position) =>
        placed("lamp:bulb", { position }),
      );
    const lamps = (known.length ? known : found()).filter(({ position }) =>
      this.objects.all.every((o) => !isLamp(o.kind) || o.position.distanceTo(position) > 0.5),
    );
    if (!lamps.length) return status("No other room to light was found.");
    await this.editing.addAll(lamps);
    status(`${lamps.length} lamps. They show at night: see Sky.`);
  }

  /** A double click: on foot, go there; otherwise come closer. On nothing: the window grows. */
  private approach(e: MouseEvent) {
    const hit = this.picker.at(e.clientX, e.clientY);
    if (!hit) return void (this.walk.on || this.presentation.resize());
    if (this.walk.on) this.walk.goTo(hit.point);
    else if (hit.object) this.viewer.framing.frame(this.objects.boxOf(hit.object));
    else if (hit.element !== null)
      this.viewer.framing.frame(boxOf(this.viewer.model, new Set([hit.element])));
  }
}
