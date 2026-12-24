// The arrow: select elements, select and move objects, turn around the building.
import type * as THREE from "three/webgpu";
import type { Selection } from "../building";
import { type Editing, placeOf } from "../editing";
import type { Placed } from "../scene/objects";
import type { Picker } from "../scene/picker";
import type { Tool } from "./tool";

type Moving = {
  object: Placed;
  before: ReturnType<typeof placeOf>;
  /** From the floor under the pointer to the object: it was not taken by its foot. */
  hold: THREE.Vector3;
  moved: boolean;
};

export class SelectTool implements Tool {
  readonly cursor = "default";
  readonly drag = "turn";
  private readonly picker: Picker;
  private readonly selection: Selection;
  private readonly editing: Editing;
  private moving: Moving | null = null;
  /** A double click on an element. */
  onOpen = (_: MouseEvent) => {};

  constructor(picker: Picker, selection: Selection, editing: Editing) {
    this.picker = picker;
    this.selection = selection;
    this.editing = editing;
  }

  /** An object follows the mouse when it is already selected: a drag may start anywhere. */
  down(e: PointerEvent) {
    const object = this.picker.at(e.clientX, e.clientY)?.object;
    if (!object || object !== this.editing.object) return false;
    const floor = this.picker.floorAt(e.clientX, e.clientY) ?? object.position;
    const hold = object.position.clone().sub(floor).setY(0);
    this.moving = { object, before: placeOf(object), hold, moved: false };
    return true;
  }

  move(e: PointerEvent) {
    if (!this.moving || !(e.buttons & 1)) return;
    const floor = this.picker.floorAt(e.clientX, e.clientY);
    if (!floor) return;
    this.moving.moved = true;
    this.editing.preview(this.moving.object, { position: floor.add(this.moving.hold) });
  }

  up() {
    if (this.moving?.moved) this.editing.settle(this.moving.object, this.moving.before);
    this.moving = null;
  }

  click(e: PointerEvent) {
    const hit = this.picker.at(e.clientX, e.clientY);
    this.editing.choose(hit?.object ?? null);
    const id = hit?.element ?? null;
    const more = e.shiftKey || e.metaKey;
    if (id !== null && more) this.selection.toggle(id);
    else if (!more) this.selection.set(id === null ? [] : [id]);
  }

  double(e: MouseEvent) {
    this.onOpen(e);
  }
}
