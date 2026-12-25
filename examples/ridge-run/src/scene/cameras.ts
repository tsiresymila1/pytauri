// Where the player looks from: behind the car, on it, inside, or from the side of the road.
import * as THREE from "three/webgpu";
import type { LookAround } from "./lookAround";
import type { Car } from "../sim/car";
import type { Pose } from "../sim/pose";
import { besideRoad, nearestPoint, RAIL } from "../sim/track";

export const VIEWS = ["chase", "far", "bonnet", "driver", "roadside"] as const;
export type ViewName = (typeof VIEWS)[number];

const CHASE = {
  chase: { distance: 6.2, height: 1.95, ahead: 1.15 },
  far: { distance: 9.5, height: 3.3, ahead: 1.4 },
};
/** Fixed to the car, in its own axes; `down`: radians. */
const ON_BOARD = {
  bonnet: { at: new THREE.Vector3(0, 1.12, 1.02), down: 0.1, fov: 68 },
  driver: { at: new THREE.Vector3(0.36, 1.045, -0.1), down: 0.1, fov: 66 },
};
const ROADSIDE = { every: 110, height: 2.4, offset: RAIL + 1.6 }; // metres

const INSIDE = RAIL - 0.5; // metres from the middle of the road

const SIDES = 56; // degrees: the narrowest view from left to right
const TALLEST = 92;

type Lean = { pitch: number; roll: number }; // radians

export class Cameras {
  view: ViewName = "chase";
  private readonly camera: THREE.PerspectiveCamera;
  private readonly look: LookAround;
  private readonly eye = new THREE.Vector3();
  private readonly wanted = new THREE.Vector3();
  private shake = 0;
  private jump = true;

  constructor(camera: THREE.PerspectiveCamera, look: LookAround) {
    this.camera = camera;
    this.look = look;
  }

  /** Go straight to the right place at the next frame. */
  snap() {
    this.jump = true;
  }

  /** Shake after a contact at this speed. */
  shock(speed: number) {
    if (speed > 1) this.shake = Math.min(0.5, speed * 0.04);
  }

  /** `body`: how the car leans, for the cameras that are on it. */
  follow(car: Car, pose: Pose, body: Lean, dt: number) {
    this.look.update(dt);
    this.camera.near = this.view === "driver" ? 0.06 : 0.3;
    if (this.view === "roadside") this.watch(car, pose);
    else if (this.view === "bonnet" || this.view === "driver")
      this.ride(body, pose, ON_BOARD[this.view]);
    else this.chase(car, pose, dt, CHASE[this.view]);
    this.jump = false;
    this.shake *= Math.exp(-6 * dt);
    this.camera.position.y += (Math.random() - 0.5) * this.shake;
    if (this.view !== "roadside") this.widen();
    this.camera.updateProjectionMatrix();
  }

  /** In a window higher than wide, see enough on the sides. */
  private widen() {
    const { aspect, fov } = this.camera;
    if (aspect >= 1.3) return;
    const tall = Math.tan((fov * Math.PI) / 360);
    const wide = Math.tan((SIDES * Math.PI) / 360) / aspect;
    this.camera.fov = Math.min(TALLEST, (Math.atan(Math.max(tall, wide)) * 360) / Math.PI);
  }

  /** Behind the car: it swings with the slides. */
  private chase(car: Car, { x, y, z, yaw }: Pose, dt: number, from: (typeof CHASE)["chase"]) {
    const speed = Math.abs(car.forward);
    const behind = yaw + Math.atan2(car.lateral, Math.max(8, speed)) * 0.6;
    const { distance, height, ahead } = from;
    this.wanted.set(x - Math.sin(behind) * distance, y + height, z - Math.cos(behind) * distance);
    if (this.jump) this.eye.copy(this.wanted);
    else {
      // follow the car exactly, ease only the swing around it
      this.eye.x += car.vx * dt;
      this.eye.z += car.vz * dt;
      this.eye.lerp(this.wanted, 1 - Math.exp(-7 * dt));
    }
    this.camera.position.copy(this.eye);
    const { yaw: turn, pitch } = this.look;
    if (turn || pitch) this.orbit(turn, pitch, x, y, z);
    this.keepInside(car);
    // turned, it looks at the car; straight, at the road ahead
    const far = 5 * Math.max(0, Math.cos(turn));
    this.camera.lookAt(x + Math.sin(yaw) * far, y + ahead, z + Math.cos(yaw) * far);
    this.camera.fov = 56 + Math.min(16, speed * 0.26);
  }

  /** On this side of the rail: it would hide the car. */
  private keepInside({ track, index }: Car) {
    const { position } = this.camera;
    const i = nearestPoint(track, position.x, position.z, index, 12) * 3;
    const [tx, tz] = [track.tangent[i], track.tangent[i + 2]];
    const offset = (position.x - track.road[i]) * tz - (position.z - track.road[i + 2]) * tx;
    const over = offset - THREE.MathUtils.clamp(offset, -INSIDE, INSIDE);
    position.x -= tz * over;
    position.z += tx * over;
  }

  /** Around the car, never under the road. */
  private orbit(turn: number, pitch: number, x: number, y: number, z: number) {
    const from = this.camera.position.sub(new THREE.Vector3(x, y, z));
    from.applyAxisAngle(new THREE.Vector3(0, 1, 0), turn);
    const distance = from.length();
    from.y = Math.max(0.45, from.y - Math.sin(pitch) * distance);
    from.setLength(distance).add(new THREE.Vector3(x, y, z));
  }

  /** Bolted on the car. */
  private ride(body: Lean, { x, y, z, yaw }: Pose, { at, down, fov }: (typeof ON_BOARD)["driver"]) {
    // the camera looks along -z, the car goes along +z
    const { yaw: turn, pitch } = this.look;
    this.camera.rotation.set(
      pitch - (body.pitch + down) * Math.cos(turn),
      yaw + turn + Math.PI,
      -body.roll * Math.cos(turn),
      "YXZ",
    );
    this.eye.copy(at).applyEuler(new THREE.Euler(body.pitch, yaw, body.roll, "YXZ"));
    this.camera.position.set(x, y, z).add(this.eye);
    this.camera.fov = fov;
  }

  /** Like on television: a camera on the verge, then the next one. */
  private watch(car: Car, { x, y, z }: Pose) {
    const { track, index } = car;
    const spacing = Math.round(ROADSIDE.every / track.step);
    const post = Math.floor(index / spacing);
    const point = Math.min(track.n - 1, Math.round((post + 0.5) * spacing));
    const side = post % 2 ? 1 : -1;
    this.camera.position.set(...besideRoad(track, point, side * ROADSIDE.offset, ROADSIDE.height));
    this.camera.lookAt(x, y + 0.7, z);
    const distance = Math.hypot(this.camera.position.x - x, this.camera.position.z - z);
    this.camera.fov = THREE.MathUtils.clamp((Math.atan(4.5 / distance) * 360) / Math.PI, 9, 60);
  }
}
