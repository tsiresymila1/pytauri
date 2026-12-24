// Moves the two car models: the player's and the ghost's.
import * as THREE from "three/webgpu";
import type { Car, Input } from "../sim/car";
import type { Pose } from "../sim/pose";
import { buildCar } from "./carModel";

const WHEEL_RADIUS = 0.33;

export class Cars {
  private readonly player = buildCar();
  private readonly ghost = buildCar(true);
  private wheelAngle = 0;

  constructor(scene: THREE.Scene) {
    this.ghost.group.visible = false;
    scene.add(this.player.group, this.ghost.group);
  }

  movePlayer(car: Car, pose: Pose, input: Input, dt: number) {
    const { group, body, wheels, brake } = this.player;
    group.position.set(pose.x, pose.y, pose.z);
    group.rotation.set(car.pitch, pose.yaw, 0, "YXZ");
    body.rotation.z = THREE.MathUtils.clamp(-car.yawRate * car.forward * 0.004, -0.07, 0.07);
    this.wheelAngle += (car.forward * dt) / WHEEL_RADIUS;
    wheels.forEach((wheel, i) => {
      if (i < 2) wheel.rotation.y = car.steer * 0.45;
      wheel.children[0].rotation.x = this.wheelAngle;
    });
    brake.emissive.setHex(input.brake > 0 ? 0xff2a18 : 0x000000);
  }

  /** `null`: no ghost to show. */
  moveGhost(pose: Pose | null) {
    this.ghost.group.visible = pose !== null;
    if (!pose) return;
    this.ghost.group.position.set(pose.x, pose.y, pose.z);
    this.ghost.group.rotation.y = pose.yaw;
  }
}
