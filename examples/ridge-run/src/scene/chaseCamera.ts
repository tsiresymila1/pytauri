// The camera behind the car: it swings with the slides and shakes with the shocks.
import * as THREE from "three/webgpu";
import type { Car } from "../sim/car";
import type { Pose } from "../sim/pose";

const DISTANCE = 6.4;
const HEIGHT = 2.3;

export class ChaseCamera {
  private readonly camera: THREE.PerspectiveCamera;
  private readonly eye = new THREE.Vector3();
  private readonly wanted = new THREE.Vector3();
  private shake = 0;
  private jump = true;

  constructor(camera: THREE.PerspectiveCamera) {
    this.camera = camera;
  }

  /** Go straight behind the car at the next frame. */
  snap() {
    this.jump = true;
  }

  follow(car: Car, { x, y, z, yaw }: Pose, dt: number) {
    const speed = Math.abs(car.forward);
    const slide = Math.atan2(car.lateral, Math.max(8, speed));
    const behind = yaw + slide * 0.6;
    this.wanted.set(x - Math.sin(behind) * DISTANCE, y + HEIGHT, z - Math.cos(behind) * DISTANCE);
    if (this.jump) this.eye.copy(this.wanted);
    else {
      // follow the car exactly, ease only the swing around it
      this.eye.x += car.vx * dt;
      this.eye.z += car.vz * dt;
      this.eye.lerp(this.wanted, 1 - Math.exp(-7 * dt));
    }
    this.jump = false;

    if (car.hit > 1) this.shake = Math.min(0.5, car.hit * 0.04);
    car.hit = 0;
    this.shake *= Math.exp(-6 * dt);
    this.camera.position.copy(this.eye);
    this.camera.position.y += (Math.random() - 0.5) * this.shake;
    this.camera.lookAt(x + Math.sin(yaw) * 5, y + 1.3, z + Math.cos(yaw) * 5);
    this.camera.fov = 58 + Math.min(16, speed * 0.26);
    this.camera.updateProjectionMatrix();
  }
}
