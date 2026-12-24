// The arrow: select elements and objects, move the objects, turn around the building.
import type { Selection } from "../building";
import type { Editing } from "../editing";
import type { Picker } from "../scene/picker";
import type { Gizmo } from "./gizmo";
import type { Tool } from "./tool";

export class SelectTool implements Tool {
  readonly cursor = "default";
  readonly drag = "turn";
  private readonly picker: Picker;
  private readonly selection: Selection;
  private readonly editing: Editing;
  private readonly gizmo: Gizmo;
  /** From the floor under the pointer to the object: it is not taken by its foot. */
  private hold: { x: number; y: number; z: number } | null = null;
  private onGizmo = false;
  /** A double click on an element. */
  onOpen = (_: MouseEvent) => {};

  constructor(picker: Picker, selection: Selection, editing: Editing, gizmo: Gizmo) {
    this.picker = picker;
    this.selection = selection;
    this.editing = editing;
    this.gizmo = gizmo;
  }

  /** An object follows the mouse when it is already selected: a drag may start anywhere. */
  down(e: PointerEvent) {
    this.onGizmo = this.gizmo.held;
    if (this.onGizmo) return false;
    const { object } = this.editing;
    if (!object || this.picker.at(e.clientX, e.clientY)?.object !== object) return false;
    const floor = this.picker.floorAt(e.clientX, e.clientY) ?? object.position;
    this.hold = object.position.clone().sub(floor);
    return true;
  }

  move(e: PointerEvent) {
    if (!this.hold || !(e.buttons & 1)) return;
    const floor = this.picker.floorAt(e.clientX, e.clientY);
    const pose = this.editing.pose;
    if (!floor || !pose) return;
    pose.position.set(floor.x + this.hold.x, floor.y + this.hold.y, floor.z + this.hold.z);
    this.editing.drag(pose);
  }

  up() {
    this.hold = null;
    this.editing.drop();
  }

  click(e: PointerEvent) {
    if (this.onGizmo) return;
    const hit = this.picker.at(e.clientX, e.clientY);
    const id = hit?.element ?? null;
    if (id !== null && (e.shiftKey || e.metaKey)) return this.selection.toggle(id);
    this.selection.set(id === null ? [] : [id]);
    if (id === null) this.editing.choose(hit?.object ?? null);
  }

  double(e: MouseEvent) {
    if (!this.onGizmo) this.onOpen(e);
  }
}
