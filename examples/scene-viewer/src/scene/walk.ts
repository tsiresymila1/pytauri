// A visit on foot: at the height of the eyes, on the floors and the stairs, not through
// the walls. Doors let one through.
import * as THREE from "three/webgpu";
import { Surroundings } from "./surroundings";
import type { Driver, Viewer } from "./viewer";

const EYES = 1.65; // metres
const STEP = 0.45; // what a foot can climb
const BODY = 0.3; // how near one gets to a wall
const PACE = { walk: 1.8, run: 5 }; // metres per second
const TURN = 1.6; // radians per second, with the keys
const DRAG = 0.0032; // radians per pixel
const UP = new THREE.Vector3(0, 1, 0);
const DOWN = new THREE.Vector3(0, -1, 0);

// places on the keyboard, not letters: W A S D is Z Q S D on a French one
const KEYS: Record<string, "ahead" | "back" | "left" | "right" | "turnLeft" | "turnRight"> = {
  KeyW: "ahead",
  ArrowUp: "ahead",
  KeyS: "back",
  ArrowDown: "back",
  KeyA: "left",
  KeyD: "right",
  ArrowLeft: "turnLeft",
  ArrowRight: "turnRight",
};

export class Walk implements Driver {
  private readonly surroundings: Surroundings;
  private readonly viewer: Viewer;
  private readonly onStop: () => void;
  private readonly pressed = new Set<string>();
  private readonly listening = new AbortController();
  private yaw = 0;
  private pitch = 0;

  constructor(viewer: Viewer, doors: Set<number>, onStop: () => void) {
    this.viewer = viewer;
    this.onStop = onStop;
    this.surroundings = new Surroundings(viewer, doors);
    viewer.controls.enabled = false;
    this.enter();
    const { signal } = this.listening;
    addEventListener("keydown", (e) => this.key(e), { signal });
    addEventListener("keyup", (e) => this.pressed.delete(e.code), { signal });
    addEventListener("blur", () => this.pressed.clear(), { signal });
    viewer.canvas.addEventListener("pointermove", (e) => this.look(e), { signal });
  }

  /** Go and stand on this point. */
  goTo(point: THREE.Vector3) {
    this.viewer.camera.position.set(point.x, point.y + EYES, point.z);
    this.viewer.redraw();
  }

  step(seconds: number) {
    const turn = this.axis("turnLeft", "turnRight") * TURN * seconds;
    const [ahead, side] = [this.axis("ahead", "back"), this.axis("right", "left")];
    this.yaw += turn;
    const shift = this.pressed.has("ShiftLeft") || this.pressed.has("ShiftRight");
    const pace = shift ? PACE.run : PACE.walk;
    const way = new THREE.Vector3(side, 0, -ahead).applyAxisAngle(UP, this.yaw);
    const moved = way.lengthSq() > 0 && this.move(way.setLength(pace * seconds));
    const climbed = this.standOnFloor(seconds);
    if (turn || moved || climbed) this.aim();
  }

  stop() {
    this.listening.abort();
    const { camera, controls } = this.viewer;
    controls.target.copy(camera.position).add(camera.getWorldDirection(new THREE.Vector3()));
    controls.enabled = true;
    this.onStop();
  }

  /** Outside, come near the building. Look the same way as before. */
  private enter() {
    const { camera, box, controls } = this.viewer;
    const { position } = camera;
    if (!box.containsPoint(position)) this.approach();
    const towards = controls.target.clone().sub(position);
    this.yaw = Math.atan2(-towards.x, -towards.z);
    this.aim();
  }

  /** Stand on its land, or on the lawn if there is none. */
  private approach() {
    const { camera, box, ground } = this.viewer;
    const start = camera.position.clone();
    for (const metres of [4, 2.5, 1.2, 4]) {
      box.clone().expandByScalar(metres).clampPoint(start, camera.position);
      camera.position.y = box.max.y + EYES; // from above: the land may be thicker than a step
      const floor = this.floor(Infinity);
      camera.position.y = (floor ?? ground) + EYES;
      if (floor !== null) return;
    }
  }

  private key(e: KeyboardEvent) {
    if (e.target instanceof HTMLInputElement || e.target instanceof HTMLSelectElement) return;
    if (e.metaKey || e.ctrlKey || e.altKey) return;
    if (!(e.code in KEYS) && !e.code.startsWith("Shift")) return;
    this.pressed.add(e.code);
    e.preventDefault();
  }

  private look(e: PointerEvent) {
    if (!(e.buttons & 3)) return;
    this.yaw += e.movementX * DRAG;
    this.pitch = THREE.MathUtils.clamp(this.pitch + e.movementY * DRAG, -1.4, 1.4);
    this.aim();
  }

  private axis(plus: string, minus: string) {
    const on = (name: string) => [...this.pressed].some((code) => KEYS[code] === name);
    return Number(on(plus)) - Number(on(minus));
  }

  /** Slides along the walls. */
  private move(way: THREE.Vector3): boolean {
    const { position } = this.viewer.camera;
    const before = position.clone();
    for (let bounce = 0; bounce < 2; bounce++) {
      const wall = this.wallAhead(way);
      if (!wall) {
        position.add(way);
        break;
      }
      const across = wall.setY(0).normalize();
      way.addScaledVector(across, -way.dot(across));
      if (way.lengthSq() < 1e-8) break;
    }
    return position.distanceToSquared(before) > 0;
  }

  /** The normal of what is in the way, at the height of a knee or of the chest. */
  private wallAhead(way: THREE.Vector3): THREE.Vector3 | null {
    const direction = way.clone().normalize();
    const { position } = this.viewer.camera;
    for (const height of [STEP + 0.05, 1.3]) {
      const from = position.clone().setY(position.y - EYES + height);
      const hit = this.surroundings.hit(from, direction, BODY + way.length());
      if (hit && Math.abs(hit.normal.y) < 0.7) return hit.normal;
    }
    return null;
  }

  /** Go up a step at once, softened; fall as things do, more or less. */
  private standOnFloor(seconds: number): boolean {
    const { position } = this.viewer.camera;
    const floor = this.floor(EYES + 30) ?? this.viewer.ground;
    const gap = floor + EYES - position.y;
    if (Math.abs(gap) < 0.002) return false;
    position.y += gap * Math.min(1, seconds * 10);
    return true;
  }

  /** The height of the floor under the camera. */
  private floor(far: number): number | null {
    const { position } = this.viewer.camera;
    const from = position.clone().setY(position.y - EYES + STEP + 0.1);
    const hit = this.surroundings.hit(from, DOWN, far, true);
    return hit && from.y - hit.distance;
  }

  private aim() {
    this.viewer.camera.rotation.set(this.pitch, this.yaw, 0, "YXZ");
    this.viewer.redraw();
  }
}
