// Draws where a person or a car goes: a click for each point.
import * as THREE from "three/webgpu";
import type { Editing } from "../editing";
import type { Picker } from "../scene/picker";
import type { Placed } from "../scene/placed";
import type { Viewer } from "../scene/viewer";
import { status } from "../ui/dom";
import type { Tool } from "./tool";

export class WayTool implements Tool {
  readonly cursor = "crosshair";
  readonly drag = "turn";
  /** The last point was put. */
  onDone = () => {};
  private readonly viewer: Viewer;
  private readonly picker: Picker;
  private readonly editing: Editing;
  private readonly line: THREE.Line;
  private points: THREE.Vector3[] = [];
  private object: Placed | null = null;

  constructor(viewer: Viewer, picker: Picker, editing: Editing) {
    this.viewer = viewer;
    this.picker = picker;
    this.editing = editing;
    const material = new THREE.LineBasicMaterial({ color: 0xffc331, depthTest: false });
    this.line = new THREE.Line(new THREE.BufferGeometry(), material);
    this.line.frustumCulled = false;
    this.line.visible = false;
    viewer.overlay.add(this.line);
  }

  enter() {
    this.object = this.editing.object;
    this.points = this.object ? [this.object.position.clone()] : [];
    status("Click where it goes, point after point. A double click ends the way.");
  }

  leave() {
    this.line.visible = false;
    if (this.object && this.points.length > 1) this.editing.send(this.object, this.points);
    this.object = null;
    this.points = [];
    this.viewer.redraw();
    status("");
  }

  click(e: PointerEvent) {
    const place = this.picker.floorAt(e.clientX, e.clientY);
    // the second click of a double click is not another point
    if (place && place.distanceTo(this.points.at(-1)!) > 0.3) this.points.push(place);
    this.draw(null);
  }

  move(e: PointerEvent) {
    if (!e.buttons) this.draw(this.picker.floorAt(e.clientX, e.clientY));
  }

  double() {
    this.onDone();
  }

  private draw(next: THREE.Vector3 | null) {
    const points = next ? [...this.points, next] : this.points;
    this.line.visible = points.length > 1;
    if (!this.line.visible) return;
    this.line.geometry.dispose();
    const raised = points.map((p) => p.clone().setY(p.y + 0.06));
    this.line.geometry = new THREE.BufferGeometry().setFromPoints(raised);
    this.viewer.redraw();
  }
}
