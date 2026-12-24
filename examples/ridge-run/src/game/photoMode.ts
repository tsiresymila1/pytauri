// Everything stops, the camera turns around the car, and a key keeps the picture.
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import * as api from "../client/apiClient";
import type { View } from "../scene/view";
import { hud } from "../ui/hud";
import type { Pose } from "../sim/pose";

export class PhotoMode {
  active = false;
  private readonly orbit: OrbitControls;
  private readonly view: View;

  constructor(view: View) {
    this.view = view;
    this.orbit = new OrbitControls(view.camera, view.renderer.domElement);
    this.orbit.enabled = false;
    this.orbit.enableDamping = true;
    this.orbit.minDistance = 1.5;
    this.orbit.maxDistance = 40;
    this.orbit.maxPolarAngle = Math.PI / 2 - 0.03; // not under the road
  }

  enter({ x, y, z, yaw }: Pose) {
    this.active = this.orbit.enabled = true;
    this.orbit.target.set(x, y + 0.7, z);
    this.view.camera.position.set(
      x + Math.sin(yaw + 0.7) * 6,
      y + 1.5,
      z + Math.cos(yaw + 0.7) * 6,
    );
    this.view.camera.near = 0.1;
    this.view.camera.fov = 45;
    this.view.camera.updateProjectionMatrix();
    this.orbit.update();
    hud.say("Drag to turn, Enter to save, P to go on", 4000);
  }

  leave() {
    this.active = this.orbit.enabled = false;
  }

  draw() {
    this.orbit.update();
    this.view.render();
  }

  /** Written by Python in the Pictures folder. */
  async save() {
    try {
      hud.say(`Saved in ${await api.photoSave(await this.picture())}`, 4000);
    } catch (e) {
      hud.say(`Not saved: ${e}`, 5000);
    }
  }

  private async picture(): Promise<ArrayBuffer> {
    const { renderer } = this.view;
    this.view.render();
    const source = renderer.domElement;
    const copy = Object.assign(document.createElement("canvas"), {
      width: source.width,
      height: source.height,
    });
    copy.getContext("2d")!.drawImage(source, 0, 0); // same task: the frame is still there
    const jpeg = await new Promise<Blob>((ok) => copy.toBlob((b) => ok(b!), "image/jpeg", 0.95));
    return jpeg.arrayBuffer();
  }
}
