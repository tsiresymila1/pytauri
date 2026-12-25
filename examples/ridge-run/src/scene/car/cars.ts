// Moves the player's car, its headlights, its dials and mirrors, and the ghost.
import * as THREE from "three/webgpu";
import type { Car, Input } from "../../sim/car";
import type { Pose } from "../../sim/pose";
import type { Track } from "../../sim/track";
import type { Assets } from "../assets";
import { BUDGET } from "../budget";
import { lamps } from "../daylight";
import { aimCabinLight } from "./cabinLight";
import { buildCar, buildGhost, type CarModel, WHEEL_RADIUS } from "./carModel";

import { Dials } from "./dials";
import { MapScreen } from "./mapScreen";
import type { Mirrors } from "./mirrors";

export class Cars {
  private readonly player: CarModel;
  private readonly ghost: THREE.Group;
  private readonly headlights = new THREE.SpotLight(0xf2f6ff, 0, 160, 0.5, 0.8, 1.3);
  private readonly mirrors: Mirrors;
  private readonly dials: Dials;
  private readonly map: MapScreen;
  // what the physics gives by steps, made continuous for the eye
  pitch = 0;
  roll = 0;
  private hands = 0;
  private steering = 0;
  private wheelAngle = 0;

  constructor(scene: THREE.Scene, assets: Assets, mirrors: Mirrors) {
    this.mirrors = mirrors;
    this.player = buildCar(assets.car);
    this.ghost = buildGhost(assets.car);
    const { live } = this.player;
    for (const name of ["left", "center", "right"] as const) {
      const glass = live(name === "center" ? "cabin-mirror_center" : `body-mirror_${name}`);
      glass.material = this.mirrors.material(name, glass.geometry);
    }
    const [dials, screen] = [live("cabin-dials"), live("cabin-screen")];
    this.dials = new Dials(dials.geometry);
    dials.material = this.dials.material;
    this.map = new MapScreen(screen.geometry);
    screen.material = this.map.material;
    this.ghost.visible = false;
    this.headlights.position.set(0, 0.75, 1.9);
    this.headlights.target.position.set(0, -1.1, 22);
    this.player.group.add(this.headlights, this.headlights.target);
    scene.add(this.player.group, this.ghost);
  }

  /** `rpm`: of the engine, for its dial. */
  movePlayer(car: Car, pose: Pose, input: Input, rpm: number, dt: number) {
    const { group, body, wheels, driver, brake } = this.player;
    group.position.set(pose.x, pose.y, pose.z);
    this.settle(car, dt);
    group.rotation.set(this.pitch, pose.yaw, 0, "YXZ");
    body.rotation.z = this.roll;
    this.wheelAngle += (car.forward * dt) / WHEEL_RADIUS;
    wheels.forEach((wheel, i) => {
      if (i < 2) wheel.rotation.y = this.steering * 0.45;
      wheel.getObjectByName("wheel")!.rotation.x = this.wheelAngle;
    });
    driver.steer(this.steering);
    brake(input.brake);
    aimCabinLight(group);
    this.dials.update(Math.abs(car.forward), rpm);
    this.map.update(pose.x, pose.z);
    this.headlights.intensity = 1500 * lamps.value;
    this.headlights.visible = lamps.value > 0;
  }

  /** The physics moves by steps, not always as many in each frame: without this, the hands
   * and the cabin tremble. */
  private settle(car: Car, dt: number) {
    const ease = (from: number, to: number, speed: number) =>
      from + (to - from) * (1 - Math.exp(-speed * dt));
    // the faster the car, the less its wheels turn
    const lock = car.steer * (0.3 + 0.7 / (1 + Math.abs(car.forward) / 14));
    this.hands = ease(this.hands, lock, 16);
    this.steering = ease(this.steering, this.hands, 16); // twice: it starts gently too
    this.pitch = ease(this.pitch, car.pitch, 12);
    const lean = THREE.MathUtils.clamp(-car.yawRate * car.forward * 0.003, -0.05, 0.05);
    this.roll = ease(this.roll, lean, 6);
  }

  setTrack(track: Track) {
    this.map.setTrack(track);
  }

  /** Before the frame itself. */
  drawMirrors(renderer: THREE.WebGPURenderer, scene: THREE.Scene, pose: Pose) {
    this.mirrors.draw(renderer, scene, pose, [this.player.group, this.ghost]);
  }

  /** From inside, the head of the driver is where the camera is. */
  showDriver(visible: boolean) {
    this.player.driver.showHead(visible);
    this.player.live("steering-merged").visible = !visible || BUDGET.cabinFromOutside;
  }

  /** `null`: no ghost to show. */
  moveGhost(pose: Pose | null) {
    this.ghost.visible = pose !== null;
    if (!pose) return;
    this.ghost.position.set(pose.x, pose.y, pose.z);
    this.ghost.rotation.y = pose.yaw;
  }
}
