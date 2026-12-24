// The triangles close to a walker. Testing thirty of them is nothing; a building has a
// million, so they are sorted out once every few steps.
import * as THREE from "three/webgpu";
import { elementOf } from "./elementStates";
import type { Viewer } from "./viewer";

const REACH = 5; // metres kept around
const FRESH = 2; // metres walked before sorting again

type Triangle = { a: THREE.Vector3; b: THREE.Vector3; c: THREE.Vector3; door: boolean };
type Obstacle = { distance: number; normal: THREE.Vector3 };

export class Surroundings {
  private readonly viewer: Viewer;
  private readonly doors: Set<number>;
  private readonly center = new THREE.Vector3(Infinity, 0, 0);
  private near: Triangle[] = [];
  private version = -1;

  /** `doors`: the elements one walks through. */
  constructor(viewer: Viewer, doors: Set<number>) {
    this.viewer = viewer;
    this.doors = doors;
  }

  /** The first thing in this direction. */
  hit(from: THREE.Vector3, direction: THREE.Vector3, far: number, doors = false): Obstacle | null {
    const walked = Math.hypot(from.x - this.center.x, from.z - this.center.z);
    if (walked > FRESH || this.version !== this.viewer.version) this.sort(from);
    const ray = new THREE.Ray(from, direction);
    const point = new THREE.Vector3();
    let best = far;
    let found: Triangle | null = null;
    for (const triangle of this.near) {
      if (triangle.door && !doors) continue;
      if (!ray.intersectTriangle(triangle.a, triangle.b, triangle.c, false, point)) continue;
      const distance = point.distanceTo(from);
      if (distance < best) [best, found] = [distance, triangle];
    }
    if (!found) return null;
    const normal = new THREE.Triangle(found.a, found.b, found.c).getNormal(new THREE.Vector3());
    return { distance: best, normal };
  }

  private sort(center: THREE.Vector3) {
    this.center.copy(center);
    this.version = this.viewer.version;
    this.near = [];
    const { model, states } = this.viewer;
    model.updateMatrixWorld(true);
    model.traverse((o) => {
      if (!(o instanceof THREE.Mesh)) return;
      const { position } = o.geometry.attributes;
      const { index } = o.geometry;
      const at = (i: number) => (index ? index.getX(i) : i);
      const corner = (i: number) =>
        new THREE.Vector3().fromBufferAttribute(position, at(i)).applyMatrix4(o.matrixWorld);
      const count = index ? index.count : position.count;
      const [a, b, c] = [new THREE.Vector3(), new THREE.Vector3(), new THREE.Vector3()];
      for (let i = 0; i < count; i += 3) {
        a.fromBufferAttribute(position, at(i)).applyMatrix4(o.matrixWorld);
        b.fromBufferAttribute(position, at(i + 1)).applyMatrix4(o.matrixWorld);
        c.fromBufferAttribute(position, at(i + 2)).applyMatrix4(o.matrixWorld);
        if (!within(center.x, a.x, b.x, c.x) || !within(center.z, a.z, b.z, c.z)) continue;
        const element = elementOf(o, at(i));
        if (element !== null && !states.isShown(element)) continue;
        const door = element !== null && this.doors.has(element);
        this.near.push({ a: corner(i), b: corner(i + 1), c: corner(i + 2), door });
      }
    });
  }
}

const within = (center: number, a: number, b: number, c: number) =>
  Math.min(a, b, c) < center + REACH && Math.max(a, b, c) > center - REACH;
