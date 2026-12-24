// The camera goes to a place instead of jumping there: one keeps knowing where one is.
import * as THREE from "three/webgpu";
import type { Driver, Viewer } from "./viewer";

const SECONDS = 0.75;

export class Flight implements Driver {
  private readonly viewer: Viewer;
  private readonly from: { position: THREE.Vector3; target: THREE.Vector3 };
  private readonly to: { position: THREE.Vector3; target: THREE.Vector3 };
  private readonly onStep: (eased: number) => void;
  private readonly seconds: number;
  private time = 0;

  constructor(
    viewer: Viewer,
    position: THREE.Vector3,
    target: THREE.Vector3,
    onStep: (eased: number) => void = () => {},
    seconds = SECONDS,
  ) {
    const { camera, controls } = viewer;
    this.viewer = viewer;
    this.from = { position: camera.position.clone(), target: controls.target.clone() };
    this.to = { position, target };
    this.onStep = onStep;
    this.seconds = seconds;
  }

  step(seconds: number) {
    this.time = Math.min(1, this.time + seconds / this.seconds);
    const eased = 1 - (1 - this.time) ** 4;
    const { camera, controls } = this.viewer;
    controls.target.lerpVectors(this.from.target, this.to.target, eased);
    // around the target, not through the building
    const [a, b] = [this.from, this.to].map(({ position, target }) =>
      new THREE.Spherical().setFromVector3(position.clone().sub(target)),
    );
    const turn =
      THREE.MathUtils.euclideanModulo(b.theta - a.theta + Math.PI, 2 * Math.PI) - Math.PI;
    const at = new THREE.Spherical(
      THREE.MathUtils.lerp(a.radius, b.radius, eased),
      THREE.MathUtils.lerp(a.phi, b.phi, eased),
      a.theta + turn * eased,
    );
    camera.position.setFromSpherical(at).add(controls.target);
    camera.lookAt(controls.target);
    this.onStep(eased);
    this.viewer.redraw();
    if (this.time === 1) this.viewer.drive(null);
  }

  stop() {}
}
