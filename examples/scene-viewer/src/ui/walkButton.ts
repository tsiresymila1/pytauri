// On foot or not.
import type * as THREE from "three/webgpu";
import type { Building } from "../building";
import type { Viewer } from "../scene/viewer";
import { Walk } from "../scene/walk";
import { byId, status } from "./dom";

export class WalkButton {
  private readonly viewer: Viewer;
  private readonly button = byId<HTMLButtonElement>("walk");
  private doors = new Set<number>();
  private walk: Walk | null = null;

  constructor(viewer: Viewer) {
    this.viewer = viewer;
    this.button.onclick = () => this.set(!this.on);
  }

  show(building: Building | null) {
    const doors = building?.elements.filter((e) => e.kind === "Door") ?? [];
    this.doors = new Set(doors.map((e) => e.id));
  }

  get on() {
    return this.walk !== null;
  }

  goTo(point: THREE.Vector3) {
    this.walk?.goTo(point);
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
