// Where the camera looks from: the whole building, a part of it, a plan. The panels float
// over the view, so what is looked at goes in the middle of what they leave.
import * as THREE from "three/webgpu";
import { Flight } from "./flight";
import type { Viewer } from "./viewer";

const ARRIVAL = 1.8; // seconds

export class Framing {
  private readonly viewer: Viewer;
  private readonly renderer: THREE.WebGPURenderer;
  /** Pixels hidden by the panels, on the left and on the right. */
  private readonly covered = { left: 0, right: 0 };
  /** The same once they are done opening or closing. */
  private readonly wanted = { left: 0, right: 0 };

  constructor(viewer: Viewer, renderer: THREE.WebGPURenderer) {
    this.viewer = viewer;
    this.renderer = renderer;
  }

  /** The whole building. */
  lookAtModel(slowly = true) {
    const size = this.viewer.box.getSize(new THREE.Vector3()).length() || 1;
    const center = this.viewer.box.getCenter(new THREE.Vector3());
    // further when there is little room between the panels
    const { clientWidth, clientHeight } = this.viewer.canvas;
    const free = clientWidth - this.wanted.left - this.wanted.right;
    const back = Math.max(1.05, 1.15 / (free / clientHeight));
    const away = new THREE.Vector3(0.62, 0.2, 0.92).multiplyScalar(size * back);
    this.viewer.camera.near = size / 500;
    this.viewer.camera.far = size * 40;
    this.viewer.camera.updateProjectionMatrix();
    this.go(center.clone().add(away), center, slowly);
  }

  /** Come to the building from a little further, and from the side. */
  arrive() {
    const { camera, controls } = this.viewer;
    const [position, target] = [camera.position.clone(), controls.target.clone()];
    const far = position.clone().sub(target).multiplyScalar(1.45);
    far.applyAxisAngle(new THREE.Vector3(0, 1, 0), -0.45);
    this.go(far.add(target), target, false);
    this.viewer.drive(new Flight(this.viewer, position, target, undefined, ARRIVAL));
  }

  /** Fly there, or be there at once. */
  go(position: THREE.Vector3, target: THREE.Vector3, slowly = true) {
    if (slowly) return this.viewer.drive(new Flight(this.viewer, position, target));
    this.viewer.drive(null);
    this.viewer.camera.position.copy(position);
    this.viewer.controls.target.copy(target);
    this.viewer.camera.lookAt(target);
    this.viewer.redraw();
  }

  /** Closer to this, from the same side. */
  frame(box: THREE.Box3) {
    const { target } = this.viewer.controls;
    const away = this.viewer.camera.position.clone().sub(target).normalize();
    const size = Math.max(1, box.getSize(new THREE.Vector3()).length());
    const center = box.getCenter(new THREE.Vector3());
    this.go(center.clone().addScaledVector(away, size * 1.6), center);
  }

  /** From above, the north at the top. */
  lookFromAbove(slowly = true) {
    const size = this.viewer.box.getSize(new THREE.Vector3());
    const center = this.viewer.box.getCenter(new THREE.Vector3());
    const height = Math.max(size.x / this.viewer.camera.aspect, size.z) * 1.45;
    this.go(center.clone().add(new THREE.Vector3(0, height, 0.01)), center, slowly);
  }

  /** Look a little aside: behind the panels, and by a part of a pixel. */
  shift(x = 0, y = 0) {
    const { width, height } = this.renderer.getDrawingBufferSize(new THREE.Vector2());
    // a photo has no panels
    const own =
      width === Math.round(this.viewer.canvas.clientWidth * this.renderer.getPixelRatio());
    const middle = (this.covered.right - this.covered.left) / 2;
    const aside = own ? middle * this.renderer.getPixelRatio() : 0;
    this.viewer.camera.setViewOffset(width, height, aside + x, y, width, height);
  }

  /** The panels opened or closed: the building slides between them. */
  cover(left: number, right: number) {
    Object.assign(this.wanted, { left, right });
    this.viewer.redraw();
  }

  slide(seconds: number) {
    const near = 1 - Math.exp(-seconds * 11);
    const gap = Math.max(
      Math.abs(this.wanted.left - this.covered.left),
      Math.abs(this.wanted.right - this.covered.right),
    );
    if (gap < 0.5) return;
    this.covered.left += (this.wanted.left - this.covered.left) * near;
    this.covered.right += (this.wanted.right - this.covered.right) * near;
    this.shift();
    this.viewer.redraw();
  }
}
