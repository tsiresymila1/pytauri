// Plants by the hundred: a drag paints them where it goes, or puts them in a row.
import * as THREE from "three/webgpu";
import type { Editing } from "../editing";
import type { Objects } from "../scene/objects";
import type { Picker } from "../scene/picker";
import { type Placed, placed } from "../scene/placed";
import type { Viewer } from "../scene/viewer";
import { status } from "../ui/dom";
import { someWay, varied } from "./scatter";
import type { Tool } from "./tool";

const TRIES = 14; // places tried each time the mouse moves
const RING = 48;

export type Stroke = "area" | "row";

export class BrushTool implements Tool {
  readonly cursor = "none";
  readonly drag = "turn";
  stroke: Stroke = "area";
  /** Metres. */
  radius = 2.5;
  /** 1: they touch; 2: there is room for another one in between. */
  spacing = 1;
  private kind = "";
  /** How wide one of them is. */
  private wide = 1;
  private readonly viewer: Viewer;
  private readonly picker: Picker;
  private readonly objects: Objects;
  private readonly editing: Editing;
  private readonly ring: THREE.Line;
  private before: readonly Placed[] | null = null;
  private painted: Placed[] = [];
  private gone: Placed[] = [];
  private start: THREE.Vector3 | null = null;

  constructor(viewer: Viewer, picker: Picker, objects: Objects, editing: Editing) {
    this.viewer = viewer;
    this.picker = picker;
    this.objects = objects;
    this.editing = editing;
    const circle = Array.from({ length: RING + 1 }, (_, i) => {
      const turn = (i / RING) * 2 * Math.PI;
      return new THREE.Vector3(Math.cos(turn), 0, Math.sin(turn));
    });
    const material = new THREE.LineBasicMaterial({ color: 0xffc331, depthTest: false });
    this.ring = new THREE.Line(new THREE.BufferGeometry().setFromPoints(circle), material);
    this.ring.visible = false;
    viewer.overlay.add(this.ring);
  }

  async take(kind: string) {
    await this.objects.prepare(kind);
    this.kind = kind;
    const size = this.objects.shapeOf(kind)!.getSize(new THREE.Vector3());
    // the crowns of trees meet; hedges stand end to end
    this.wide = varied(kind) ? Math.max(size.x, size.z) * 0.7 : Math.max(size.x, size.z);
    const row = "Drag from one end of the row to the other.";
    status(this.stroke === "row" ? row : "Drag to plant. Hold Alt to take away.");
  }

  leave() {
    this.ring.visible = false;
    this.viewer.redraw();
    status("");
  }

  down(e: PointerEvent) {
    this.start = this.picker.floorAt(e.clientX, e.clientY);
    if (!this.start) return false;
    this.before = this.objects.all;
    [this.painted, this.gone] = [[], []];
    this.go(e);
    return true;
  }

  move(e: PointerEvent) {
    const place = this.picker.floorAt(e.clientX, e.clientY);
    this.ring.visible = Boolean(place);
    if (place) this.ring.position.copy(place).setY(place.y + 0.05);
    this.ring.scale.setScalar(this.stroke === "row" ? 0.3 : this.radius);
    this.viewer.redraw();
    if (this.before && e.buttons & 1) this.go(e);
  }

  up() {
    if (!this.before) return;
    const { painted, gone } = this;
    this.objects.set(this.before);
    this.before = null;
    if (gone.length) this.editing.removeAll(gone);
    if (painted.length) void this.editing.addAll(painted);
    if (painted.length) status(`${painted.length} planted.`);
  }

  private go(e: PointerEvent) {
    const place = this.picker.floorAt(e.clientX, e.clientY);
    if (!place) return;
    if (e.altKey) this.erase(place);
    else if (this.stroke === "row") this.line(this.start!, place);
    else this.spread(place);
    const gone = new Set(this.gone);
    this.objects.set([...this.before!.filter((o) => !gone.has(o)), ...this.painted]);
  }

  private erase(place: THREE.Vector3) {
    const near = (o: Placed) => o.position.distanceTo(place) < this.radius;
    this.gone.push(...this.before!.filter((o) => o.kind === this.kind && near(o)));
  }

  private spread(place: THREE.Vector3) {
    const apart = this.wide * this.spacing;
    const taken = [...this.before!, ...this.painted].filter((o) => o.kind === this.kind);
    for (let i = 0; i < TRIES; i++) {
      const [turn, out] = [Math.random() * 2 * Math.PI, Math.sqrt(Math.random()) * this.radius];
      const position = new THREE.Vector3(
        place.x + Math.cos(turn) * out,
        place.y,
        place.z + Math.sin(turn) * out,
      );
      if (taken.some((o) => o.position.distanceTo(position) < apart)) continue;
      const own = this.floorUnder(position);
      if (!own) continue;
      const plant = placed(this.kind, { position: own, ...(varied(this.kind) && someWay()) });
      taken.push(plant);
      this.painted.push(plant);
    }
  }

  private line(from: THREE.Vector3, to: THREE.Vector3) {
    const way = to.clone().sub(from).setY(0);
    const apart = this.wide * this.spacing;
    const count = Math.floor(way.length() / apart) + 1;
    way.normalize();
    const turn = Math.atan2(-way.z, way.x); // their width goes along the row
    this.painted = Array.from({ length: Math.min(count, 300) }, (_, i) => {
      const position = from.clone().addScaledVector(way, i * apart);
      const own = this.painted[i]; // it keeps its shape while the row grows
      const look = varied(this.kind) ? (own ?? someWay()) : { turn };
      return placed(this.kind, { ...look, position: this.floorUnder(position) ?? position });
    });
  }

  /** Not on a slope that is too high, nor inside the building. */
  private floorUnder(place: THREE.Vector3) {
    const down = new THREE.Vector3(0, -1, 0);
    const above = place.clone().setY(place.y + 1.5);
    const hit = this.viewer.triangles.hit(above, down, 3);
    if (hit) return above.setY(above.y - hit.distance);
    return Math.abs(place.y - this.viewer.ground) < 1.5
      ? place.clone().setY(this.viewer.ground)
      : null;
  }
}
