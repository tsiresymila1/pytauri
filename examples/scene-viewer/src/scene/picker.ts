// What is under the pointer: the element, the point, and the nearest corner.
import * as THREE from "three/webgpu";
import { elementOf } from "./elementStates";
import type { Viewer } from "./viewer";

const SNAP = 14; // pixels

export type Hit = { point: THREE.Vector3; element: number | null };

export class Picker {
  private readonly viewer: Viewer;
  private readonly ray = new THREE.Raycaster();

  constructor(viewer: Viewer) {
    this.viewer = viewer;
  }

  /** Hidden elements, and what the section removed, let the ray through. */
  at(x: number, y: number): Hit | null {
    const { left, top, width, height } = this.viewer.canvas.getBoundingClientRect();
    const place = new THREE.Vector2(((x - left) / width) * 2 - 1, 1 - ((y - top) / height) * 2);
    this.ray.setFromCamera(place, this.viewer.camera);
    for (const { object, face, point } of this.ray.intersectObject(this.viewer.model, true)) {
      const mesh = object as THREE.Mesh;
      const element = elementOf(mesh, face!.a);
      if (element !== null && !this.viewer.states.isShown(element)) continue;
      if (!this.viewer.section.keeps(point)) continue;
      return { element, point: this.snap(mesh, face!, point, x - left, y - top) };
    }
    return null;
  }

  /** Where a point of the model is on the page, in pixels of the canvas. */
  toPage(point: THREE.Vector3) {
    const { x, y, z } = point.clone().project(this.viewer.camera);
    const { clientWidth, clientHeight } = this.viewer.canvas;
    return { x: ((x + 1) / 2) * clientWidth, y: ((1 - y) / 2) * clientHeight, visible: z < 1 };
  }

  private snap(
    mesh: THREE.Mesh,
    { a, b, c }: THREE.Face,
    point: THREE.Vector3,
    x: number,
    y: number,
  ) {
    const { position } = mesh.geometry.attributes;
    let nearest = point;
    let best = SNAP;
    for (const corner of [a, b, c]) {
      const place = new THREE.Vector3()
        .fromBufferAttribute(position, corner)
        .applyMatrix4(mesh.matrixWorld);
      const page = this.toPage(place);
      const distance = Math.hypot(page.x - x, page.y - y);
      if (distance < best) [nearest, best] = [place, distance];
    }
    return nearest;
  }
}
