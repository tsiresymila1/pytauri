// Moves the two cars: the player's and the ghost.
import * as THREE from "three/webgpu";
import type { Car, Input } from "../sim/car";
import type { Pose } from "../sim/pose";
import type { Assets } from "./assets";
import { buildCar, buildGhost, type CarModel, WHEEL_RADIUS } from "./carModel";

export class Cars {
  private readonly player: CarModel;
  private readonly ghost: THREE.Group;
  private wheelAngle = 0;

  constructor(scene: THREE.Scene, assets: Assets) {
    this.player = buildCar(assets.car);
    this.ghost = buildGhost(assets.car);
    this.ghost.visible = false;
    scene.add(this.player.group, this.ghost);
  }

  movePlayer(car: Car, pose: Pose, input: Input, dt: number) {
    const { group, body, wheels, driver, brake } = this.player;
    group.position.set(pose.x, pose.y, pose.z);
    group.rotation.set(car.pitch, pose.yaw, 0, "YXZ");
    body.rotation.z = THREE.MathUtils.clamp(-car.yawRate * car.forward * 0.003, -0.05, 0.05);
    this.wheelAngle += (car.forward * dt) / WHEEL_RADIUS;
    wheels.forEach((wheel, i) => {
      if (i < 2) wheel.rotation.y = car.steer * 0.45;
      wheel.getObjectByName("wheel")!.rotation.x = this.wheelAngle;
    });
    driver.steer(car.steer);
    brake(input.brake);
  }

  /** `null`: no ghost to show. */
  moveGhost(pose: Pose | null) {
    this.ghost.visible = pose !== null;
    if (!pose) return;
    this.ghost.position.set(pose.x, pose.y, pose.z);
    this.ghost.rotation.y = pose.yaw;
  }
}
