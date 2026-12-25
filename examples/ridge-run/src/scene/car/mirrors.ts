// What is behind the car, drawn once in a small picture; the three mirrors, and the one
// laid over the screen, each show their part of it.
import * as THREE from "three/webgpu";
import { mix, positionGeometry, smoothstep, texture, uniform, vec2, vec3 } from "three/tsl";
import type { Node } from "three/webgpu";
import type { Pose } from "../../sim/pose";
import { BUDGET } from "../budget";

const SIZE = [1024, 300] as const; // pixels
const WIDE = 100; // degrees, from one side to the other
const EYE = { height: 1.12, back: 1.2 }; // metres

/** The part of the picture in each mirror: from its left, from its bottom, width, height. */
const PARTS = {
  left: [0.03, 0.14, 0.34, 0.72],
  center: [0.29, 0.22, 0.42, 0.52],
  right: [0.63, 0.14, 0.34, 0.72],
} as const;
export type MirrorName = keyof typeof PARTS;

export class Mirrors {
  private readonly picture = new THREE.RenderTarget(...SIZE, {
    type: THREE.HalfFloatType,
    samples: BUDGET.samples,
  });
  private readonly camera: THREE.PerspectiveCamera;
  private frame = 0;

  constructor() {
    const ratio = SIZE[0] / SIZE[1];
    const tall = 2 * Math.atan(Math.tan((WIDE * Math.PI) / 360) / ratio);
    this.camera = new THREE.PerspectiveCamera((tall * 180) / Math.PI, ratio, 0.5, 700);
  }

  /** `at`: across and up in the mirror, 0 to 1. What is on the left stays on the left. */
  reflection(name: MirrorName, at: Node<"vec2">): Node<"vec3"> {
    const [x, y, width, height] = PARTS[name];
    const u = at.x.mul(width).add(x).oneMinus(); // the camera looks backwards: turned over
    return texture(this.picture.texture, vec2(u, at.y.mul(height).add(y).oneMinus())).rgb;
  }

  /** The glass of a mirror of the car, facing backwards. */
  material(name: MirrorName, geometry: THREE.BufferGeometry) {
    geometry.computeBoundingBox();
    const { min, max } = geometry.boundingBox!;
    const low = uniform(new THREE.Vector2(min.x, min.y));
    const size = uniform(new THREE.Vector2(max.x - min.x, max.y - min.y));
    // seen from the back, x goes to the left
    const at = positionGeometry.xy.sub(low).div(size);
    const material = new THREE.MeshBasicNodeMaterial({ side: THREE.DoubleSide, fog: false });
    const edge = smoothstep(0, 0.05, at.y).mul(smoothstep(1, 0.95, at.y));
    const seen = this.reflection(name, vec2(at.x.oneMinus(), at.y));
    material.colorNode = mix(vec3(0.01), seen.mul(vec3(0.88, 0.92, 0.94)), edge);
    return material;
  }

  /** `hidden`: what must not be seen, the car itself. */
  draw(
    renderer: THREE.WebGPURenderer,
    scene: THREE.Scene,
    { x, y, z, yaw }: Pose,
    hidden: THREE.Object3D[],
  ) {
    if (this.frame++ % BUDGET.mirrorEvery) return;
    const { camera } = this;
    camera.position.set(x - Math.sin(yaw) * EYE.back, y + EYE.height, z - Math.cos(yaw) * EYE.back);
    camera.rotation.set(-0.02, yaw, 0, "YXZ"); // a camera looks along -z: backwards already
    const was = hidden.map((o) => o.visible);
    for (const o of hidden) o.visible = false;
    renderer.setRenderTarget(this.picture);
    renderer.render(scene, camera);
    renderer.setRenderTarget(null);
    hidden.forEach((o, i) => (o.visible = was[i]));
  }
}
