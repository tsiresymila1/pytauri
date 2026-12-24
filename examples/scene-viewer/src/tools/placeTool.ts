// Puts objects around the building: one follows the pointer until the click.
import * as THREE from "three/webgpu";
import type { Editing } from "../editing";
import type { Objects, Placed } from "../scene/objects";
import type { Picker } from "../scene/picker";
import { status } from "../ui/dom";
import type { Tool } from "./tool";

const VARIED = ["tree", "wide-tree"]; // two trees are never the same

export class PlaceTool implements Tool {
  readonly cursor = "copy";
  readonly drag = "turn";
  /** Called once the object is there; `more`: Shift was held, to put others. */
  onPlaced = (_: Placed, _more: boolean) => {};
  private readonly picker: Picker;
  private readonly objects: Objects;
  private readonly editing: Editing;
  private ghost: Placed | null = null;

  constructor(picker: Picker, objects: Objects, editing: Editing) {
    this.picker = picker;
    this.objects = objects;
    this.editing = editing;
  }

  /** The next object to put. */
  async take(kind: string) {
    await this.objects.prepare(kind);
    this.drop();
    const varied = VARIED.includes(kind);
    this.ghost = {
      kind,
      position: new THREE.Vector3(0, -1000, 0), // out of sight until the pointer comes
      turn: varied ? Math.random() * 2 * Math.PI : 0,
      size: varied ? 0.85 + Math.random() * 0.3 : 1,
    };
    this.objects.add(this.ghost);
    status("Click where it goes. Hold Shift to put several.");
  }

  leave() {
    this.drop();
    status("");
  }

  move(e: PointerEvent) {
    if (!this.ghost || e.buttons) return;
    this.follow(e);
  }

  click(e: PointerEvent) {
    if (this.ghost) void this.put(e);
  }

  private async put(e: PointerEvent) {
    this.follow(e);
    const { kind, position, turn, size } = this.ghost!;
    if (position.y < -999) return; // the sky
    this.drop();
    this.onPlaced(await this.editing.add(kind, position, turn, size), e.shiftKey);
  }

  private follow(e: PointerEvent) {
    const position = this.picker.floorAt(e.clientX, e.clientY);
    if (position) this.editing.preview(this.ghost!, { position });
  }

  private drop() {
    if (this.ghost) this.objects.remove(this.ghost);
    this.ghost = null;
  }
}
