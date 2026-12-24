// The arrows, the ring and the handles that move, turn and resize what is selected.
import * as THREE from "three/webgpu";
import { TransformControls } from "three/addons/controls/TransformControls.js";
import type { Editing } from "../editing";
import type { Viewer } from "../scene/viewer";

export type Mode = "translate" | "rotate" | "scale";
const STEP = { move: 0.05, turn: Math.PI / 24 }; // with Shift

export class Gizmo {
  private readonly controls: TransformControls;
  private readonly editing: Editing;
  /** What the gizmo holds: what is selected copies it. */
  private readonly handle = new THREE.Object3D();
  private readonly helper: THREE.Object3D;
  private allowed = true;

  constructor(viewer: Viewer, editing: Editing) {
    this.editing = editing;
    this.controls = new TransformControls(viewer.camera, viewer.canvas);
    this.controls.setSize(0.75);
    this.controls.setSpace("local");
    this.helper = this.controls.getHelper();
    viewer.extras.add(this.handle);
    viewer.overlay.add(this.helper);
    this.controls.addEventListener("change", () => viewer.redraw());
    this.controls.addEventListener("dragging-changed", ({ value }) => {
      viewer.controls.enabled = !value;
      if (!value) editing.drop();
    });
    this.controls.addEventListener("objectChange", () => this.drag());
    addEventListener("keydown", (e) => e.key === "Shift" && this.snap(true));
    addEventListener("keyup", (e) => e.key === "Shift" && this.snap(false));
    editing.onChange(() => this.follow());
  }

  get mode() {
    return this.controls.mode as Mode;
  }

  set mode(mode: Mode) {
    this.controls.setMode(mode);
    // things stand on the ground: they only turn around the vertical
    this.controls.showX = this.controls.showZ = mode !== "rotate";
    this.controls.showY = true;
  }

  /** Is the mouse on it? Then a click is not for what is behind. */
  get held() {
    return this.controls.object !== undefined && this.controls.axis !== null;
  }

  /** Not while painting or walking. */
  allow(on: boolean) {
    this.allowed = on;
    this.follow();
  }

  private follow() {
    if (this.controls.dragging) return;
    const pose = this.allowed ? this.editing.pose : null;
    if (!pose) return void this.controls.detach();
    this.handle.position.copy(pose.position);
    this.handle.rotation.set(0, pose.turn, 0);
    this.handle.scale.copy(pose.size);
    this.handle.updateMatrixWorld();
    this.controls.attach(this.handle);
  }

  private drag() {
    const { position, scale, quaternion } = this.handle;
    const turn = new THREE.Euler().setFromQuaternion(quaternion, "YXZ").y;
    const size = scale.clone().max(new THREE.Vector3(0.02, 0.02, 0.02));
    this.editing.drag({ position: position.clone(), turn, size });
  }

  private snap(on: boolean) {
    this.controls.setTranslationSnap(on ? STEP.move : null);
    this.controls.setRotationSnap(on ? STEP.turn : null);
    this.controls.setScaleSnap(on ? STEP.move : null);
  }
}
