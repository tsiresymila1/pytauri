// What is under the pointer: an element or an object, the point, and the nearest corner.
import * as THREE from "three/webgpu";
import { elementOf } from "./elementStates";
import type { Objects } from "./objects";
import type { Placed } from "./placed";
import type { Viewer } from "./viewer";

const SNAP = 14; // pixels
const DOWN = new THREE.Vector3(0, -1, 0);
const LEVEL = 0.6; // a face that looks up more than this is a floor

export type Hit = {
  point: THREE.Vector3;
  mesh: THREE.Mesh;
  element: number | null;
  object: Placed | null;
};

export class Picker {
  private readonly viewer: Viewer;
  private readonly objects: Objects;
  private readonly ray = new THREE.Raycaster();

  constructor(viewer: Viewer, objects: Objects) {
    this.viewer = viewer;
    this.objects = objects;
  }

  at(x: number, y: number): Hit | null {
    this.aim(x, y);
    const [first] = this.hits([this.viewer.model, this.viewer.extras]);
    if (!first) return null;
    const mesh = first.object as THREE.Mesh;
    const object = first.instanceId === undefined ? null : this.objects.at(mesh, first.instanceId);
    const element = object ? null : elementOf(mesh, first.face!.a);
    const point = object ? first.point : this.snap(mesh, first.face!, first.point, x, y);
    return { point, mesh, element, object };
  }

  /** The nearest thing, lawn included. */
  surfaceAt(x: number, y: number): THREE.Vector3 | null {
    this.aim(x, y);
    const { model, extras, environment } = this.viewer;
    return this.hits([model, extras, environment.ground])[0]?.point ?? null;
  }

  /** Where an object put under the pointer would stand. */
  floorAt(x: number, y: number): THREE.Vector3 | null {
    this.aim(x, y);
    const places = [this.viewer.model, this.viewer.environment.ground];
    const [hit] = this.hits(places);
    if (!hit) return null;
    const normal = hit.face!.normal.clone().transformDirection(hit.object.matrixWorld);
    if (Math.abs(normal.y) > LEVEL) return hit.point;
    // a wall: at its foot, on the side of the camera
    if (normal.dot(this.ray.ray.direction) > 0) normal.negate();
    const from = hit.point.clone().addScaledVector(normal, 0.3);
    this.ray.set(from, DOWN);
    return this.hits(places)[0]?.point ?? null;
  }

  /** Where a point of the model is on the page, in pixels of the canvas. */
  toPage(point: THREE.Vector3) {
    const { x, y, z } = point.clone().project(this.viewer.camera);
    const { clientWidth, clientHeight } = this.viewer.canvas;
    return { x: ((x + 1) / 2) * clientWidth, y: ((1 - y) / 2) * clientHeight, visible: z < 1 };
  }

  private aim(x: number, y: number) {
    const { left, top, width, height } = this.viewer.canvas.getBoundingClientRect();
    const place = new THREE.Vector2(((x - left) / width) * 2 - 1, 1 - ((y - top) / height) * 2);
    this.ray.setFromCamera(place, this.viewer.camera);
  }

  /** Hidden elements, and what the section removed, let the ray through. */
  private hits(places: THREE.Object3D[]) {
    const { states, section } = this.viewer;
    return this.ray.intersectObjects(places, true).filter(({ object, face, point }) => {
      if (!(object instanceof THREE.Mesh) || !object.visible) return false;
      const element = elementOf(object, face!.a);
      return section.keeps(point) && (element === null || states.isShown(element));
    });
  }

  private snap(mesh: THREE.Mesh, face: THREE.Face, point: THREE.Vector3, x: number, y: number) {
    const { left, top } = this.viewer.canvas.getBoundingClientRect();
    const { position } = mesh.geometry.attributes;
    let nearest = point;
    let best = SNAP;
    for (const corner of [face.a, face.b, face.c]) {
      const place = new THREE.Vector3()
        .fromBufferAttribute(position, corner)
        .applyMatrix4(mesh.matrixWorld);
      const page = this.toPage(place);
      const distance = Math.hypot(page.x - (x - left), page.y - (y - top));
      if (distance < best) [nearest, best] = [place, distance];
    }
    return nearest;
  }
}
