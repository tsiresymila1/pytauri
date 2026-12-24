// The parts of the application, and how they answer each other.
import { type Building, type OpenScene, Selection } from "./building";
import { Editing } from "./editing";
import { DetailsPanel } from "./panels/detailsPanel";
import { LookPanel } from "./panels/lookPanel";
import { MaterialsPanel } from "./panels/materialsPanel";
import { ObjectsPanel } from "./panels/objectsPanel";
import { FilmDock } from "./panels/filmDock";
import { PosePanel } from "./panels/posePanel";
import { PhotoPanel } from "./panels/photoPanel";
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
import { lampPlaces } from "./scene/rooms";
import { Shaper } from "./scene/shaper";
import type { Viewer } from "./scene/viewer";
import { Gizmo } from "./tools/gizmo";
import { MeasureTool } from "./tools/measureTool";
import { PaintTool } from "./tools/paintTool";
import { PlaceTool } from "./tools/placeTool";
import { SelectTool } from "./tools/select";
import { Toolbox } from "./tools/toolbox";
import { byId, status } from "./ui/dom";
import { Layout } from "./ui/layout";
import { Presentation } from "./ui/presentation";
import { Tabs } from "./ui/tabs";
import { WalkButton } from "./ui/walkButton";
import { Visibility } from "./visibility";

const STEP = 0.2; // metres from the ground up to the floor

export type ToolName = "select" | "slide" | "turn" | "zoom" | "measure" | "paint" | "place";

export class App {
  readonly viewer: Viewer;
  readonly selection = new Selection();
  readonly visibility: Visibility;
  readonly objects: Objects;
  readonly picker: Picker;
  readonly painter: Painter;
  readonly shaper: Shaper;
  readonly editing: Editing;
  readonly gizmo: Gizmo;
  readonly toolbox: Toolbox<ToolName>;
  readonly tabs = new Tabs(byId("rail"), byId("panel"));
  readonly section: SectionPanel;
  readonly walk: WalkButton;
  readonly presentation = new Presentation();
  readonly photo: PhotoPanel;
  readonly record: RecordButton;
  readonly film: FilmDock;
  readonly weather: WeatherPanel;
  readonly project: Project;
  building: Building | null = null;
  private readonly parts: Parts;
  private readonly place: PlaceTool;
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
    this.editing = new Editing(this.objects, this.painter, this.shaper, this.visibility);
    this.gizmo = new Gizmo(viewer, this.editing);
    this.details = new DetailsPanel(this.selection);
    this.tree = new TreePanel(this.visibility, this.selection);
    this.section = new SectionPanel(viewer);
    this.sun = new SunPanel(viewer);
    this.path = new CameraPath(viewer, this.sun);
    this.film = new FilmDock(viewer, this.path);
    this.weather = new WeatherPanel(viewer);
    this.photo = new PhotoPanel(viewer);
    this.record = new RecordButton(viewer);
    this.walk = new WalkButton(viewer);
    new LookPanel(viewer);
    new PosePanel(this.editing);
    this.layout = new Layout(viewer, this.tabs);
    const { objects, painter, shaper, visibility, path, weather } = this;
    this.parts = { objects, painter, shaper, visibility, path, weather, guids: [] };
    this.project = new Project(this.parts, (e) => status(String(e)));

    const select = new SelectTool(this.picker, this.selection, this.editing, this.gizmo);
    const measures = new Measures(this.picker, byId<SVGSVGElement>("measures"));
    const paint = new PaintTool(this.picker, this.painter, this.editing);
    this.place = new PlaceTool(this.picker, this.objects, this.editing);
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
      },
      "select",
    );
    const materials = new MaterialsPanel(paint, () => this.toolbox.set("paint"));
    new ObjectsPanel(
      (kind) => this.take(kind),
      () => void this.lightRooms(),
    );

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
      if (elements.length) this.tabs.open("details");
    });
    let chosen: unknown = null;
    this.editing.onChange(() => {
      const { object } = this.editing;
      if (object && object !== chosen) this.tabs.open("details");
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

  /** The tool in the hand changed. */
  onTool = (_: ToolName) => {};
  onHistory = () => {};

  async show(scene: OpenScene, url: string) {
    status("Loading…");
    await this.project.close();
    const building = scene.building ?? null;
    this.building = building;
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
    byId("title").textContent = building?.name || nameOf(scene.source);
    byId("stats").textContent = describe(scene);
    await Promise.all([this.schedule.show(building), this.sun.show(building)]);
    status("");
    await this.project.open(scene.source).catch((e) => status(String(e)));
    this.film.refresh();
    this.objects.settled();
    this.layout.update();
  }

  selectAll() {
    const all = this.building?.elements.map((e) => e.id) ?? [];
    this.selection.set(all.filter((id) => !this.visibility.hidden.has(id)));
  }

  deselect() {
    this.selection.set([]);
    this.editing.choose(null);
  }

  private take(kind: string) {
    this.toolbox.set("place");
    status("Loading the object…");
    this.place.take(kind).catch((e) => {
      this.toolbox.set("select");
      status(`This object cannot be opened: ${e}`);
    });
  }

  /** A lamp under the ceiling of each room. */
  async lightRooms() {
    const floors = this.building?.storeys.map((s) => s.elevation) ?? [];
    const { box } = this.viewer;
    const places = lampPlaces(this.viewer, floors.length ? floors : [box.min.y]);
    if (!places.length) return status("No closed room was found.");
    await this.editing.addAll("lamp:bulb", places);
    status(`${places.length} rooms have a lamp. They show at night: see Sky.`);
  }

  /** A double click: on foot, go there; otherwise come closer. */
  private approach(e: MouseEvent) {
    const hit = this.picker.at(e.clientX, e.clientY);
    if (!hit) return;
    if (this.walk.on) this.walk.goTo(hit.point);
    else if (hit.object) this.viewer.frame(this.objects.boxOf(hit.object));
    else if (hit.element !== null)
      this.viewer.frame(boxOf(this.viewer.model, new Set([hit.element])));
  }
}

/** Under the storey that is closest to zero: others are cellars. `null`: under the whole model. */
function groundLevel({ storeys, elements }: Building): number | null {
  if (!storeys.length || elements.some((e) => e.kind === "Site")) return null; // it has its own ground
  const levels = storeys.map((s) => s.elevation);
  return levels.reduce((a, b) => (Math.abs(b) < Math.abs(a) ? b : a)) - STEP;
}

const nameOf = (path: string) => path.split(/[\\/]/).at(-1)!;

function describe({ building, faces, faces_before }: OpenScene) {
  const triangles = `${faces.toLocaleString()} triangles`;
  if (building) {
    const rooms = building.rooms.length ? `, ${building.rooms.length} rooms` : "";
    return `${building.elements.length} elements${rooms}`;
  }
  return faces < faces_before
    ? `${triangles}, simplified from ${faces_before.toLocaleString()}`
    : triangles;
}
