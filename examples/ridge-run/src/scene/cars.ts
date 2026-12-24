// Moves the two cars: the player's and the ghost.
import * as THREE from "three/webgpu";
import type { Car, Input } from "../sim/car";
import type { Pose } from "../sim/pose";
import { buildCar, buildGhost } from "./car/carModel";
import { WHEEL_RADIUS } from "./car/wheel";

export class Cars {
  private readonly player = buildCar();
  private readonly ghost = buildGhost();
  private wheelAngle = 0;

  constructor(scene: THREE.Scene) {
    this.ghost.visible = false;
    scene.add(this.player.group, this.ghost);
  }

  movePlayer(car: Car, pose: Pose, input: Input, dt: number) {
    const { group, body, wheels, brake } = this.player;
    group.position.set(pose.x, pose.y, pose.z);
    group.rotation.set(car.pitch, pose.yaw, 0, "YXZ");
    body.rotation.z = THREE.MathUtils.clamp(-car.yawRate * car.forward * 0.003, -0.05, 0.05);
    this.wheelAngle += (car.forward * dt) / WHEEL_RADIUS;
    wheels.forEach((wheel, i) => {
      if (i < 2) wheel.rotation.y = car.steer * 0.45;
      wheel.children[0].rotation.x = this.wheelAngle;
    });
    brake.value = input.brake;
  }

  /** `null`: no ghost to show. */
  moveGhost(pose: Pose | null) {
    this.ghost.visible = pose !== null;
    if (!pose) return;
    this.ghost.position.set(pose.x, pose.y, pose.z);
    this.ghost.rotation.y = pose.yaw;
  }
}
