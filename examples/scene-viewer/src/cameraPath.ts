// The flythrough: viewpoints, and a smooth curve through them.
import * as THREE from "three/webgpu";
import type { Viewer } from "./viewer";

type Viewpoint = { position: THREE.Vector3; target: THREE.Vector3 };

export class CameraPath {
  readonly viewpoints: Viewpoint[] = [];
  private readonly viewer: Viewer;

  constructor(viewer: Viewer) {
    this.viewer = viewer;
  }

  /** Add where the camera is now. */
  add() {
    const { camera, controls } = this.viewer;
    this.viewpoints.push({ position: camera.position.clone(), target: controls.target.clone() });
  }

  remove(index: number) {
    this.viewpoints.splice(index, 1);
  }

  clear() {
    this.viewpoints.length = 0;
  }

  goTo(index: number) {
    const { position, target } = this.viewpoints[index];
    this.moveCamera(position, target);
  }

  /** Put the camera at `t` in [0, 1] along the path, starting and stopping gently. */
  seek(t: number) {
    const eased = t * t * (3 - 2 * t);
    const at = (points: THREE.Vector3[]) =>
      new THREE.CatmullRomCurve3(points, false, "centripetal").getPoint(eased);
    this.moveCamera(
      at(this.viewpoints.map((v) => v.position)),
      at(this.viewpoints.map((v) => v.target)),
    );
  }

  /** Fly through the path on the screen. */
  play(seconds: number) {
    const { viewer } = this;
    const orbit = viewer.onFrame;
    const start = performance.now();
    viewer.onFrame = () => {
      const t = (performance.now() - start) / 1000 / seconds;
      this.seek(Math.min(t, 1));
      if (t >= 1) viewer.onFrame = orbit;
    };
  }

  private moveCamera(position: THREE.Vector3, target: THREE.Vector3) {
    const { camera, controls } = this.viewer;
    camera.position.copy(position);
    controls.target.copy(target);
    camera.lookAt(target);
  }
}
