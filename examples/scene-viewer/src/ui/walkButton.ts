// On foot or not.
import type { Building } from "../building";
import type { Picker } from "../scene/picker";
import type { Viewer } from "../scene/viewer";
import { Walk } from "../scene/walk";
import { byId, status } from "./dom";

export class WalkButton {
  private readonly viewer: Viewer;
  private readonly button = byId<HTMLButtonElement>("walk");
  private doors = new Set<number>();
  private walk: Walk | null = null;

  constructor(viewer: Viewer, picker: Picker) {
    this.viewer = viewer;
    this.button.onclick = () => this.set(!this.on);
    viewer.canvas.addEventListener("dblclick", (e) => {
      const hit = this.walk && picker.at(e.clientX, e.clientY);
      if (hit) this.walk!.goTo(hit.point);
    });
  }

  show(building: Building | null) {
    const doors = building?.elements.filter((e) => e.kind === "Door") ?? [];
    this.doors = new Set(doors.map((e) => e.id));
  }

  get on() {
    return this.walk !== null;
  }

  set(on: boolean) {
    if (!on) return this.viewer.drive(null);
    this.viewer.drive(null);
    this.walk = new Walk(this.viewer, this.doors, () => this.left());
    this.viewer.drive(this.walk);
    this.button.ariaPressed = "true";
    status("Arrows to walk, drag to look around, Shift to run, double-click a floor to go there.");
  }

  private left() {
    this.walk = null;
    this.button.ariaPressed = "false";
    status("");
  }
}
