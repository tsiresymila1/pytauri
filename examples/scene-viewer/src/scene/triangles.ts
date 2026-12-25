// The triangles of the building, sorted by place. A building has a hundred thousand of
// them: to know what a lamp or a walker meets, only those on the way are looked at.
import * as THREE from "three/webgpu";
import { elementOf } from "./elementStates";
import type { Viewer } from "./viewer";

const CELL = 1; // metres, seen from above
const WIDE = 900; // cells: a triangle over more than this is always looked at

export type Obstacle = { distance: number; normal: THREE.Vector3; element: number | null };

export class Triangles {
  /** Nine numbers for each. */
  private readonly points: number[] = [];
  private readonly elements: (number | null)[] = [];
  private readonly cells = new Map<string, number[]>();
  private readonly wide: number[] = [];

  constructor({ model, states }: Viewer) {
    const corner = new THREE.Vector3();
    model.updateMatrixWorld(true);
    model.traverse((o) => {
      if (!(o instanceof THREE.Mesh) || !o.visible) return;
      const { position } = o.geometry.attributes;
      const { index } = o.geometry;
      const at = (i: number) => (index ? index.getX(i) : i);
      const count = index ? index.count : position.count;
      for (let i = 0; i < count; i += 3) {
        const element = elementOf(o, at(i));
        if (element !== null && !states.isShown(element)) continue;
        for (let k = 0; k < 3; k++) {
          corner.fromBufferAttribute(position, at(i + k)).applyMatrix4(o.matrixWorld);
          this.points.push(corner.x, corner.y, corner.z);
        }
        this.elements.push(element);
        this.sort(this.elements.length - 1);
      }
    });
  }

  /** The first one in this direction. `through`: elements that do not stop anything. */
  hit(
    from: THREE.Vector3,
    direction: THREE.Vector3,
    far = Infinity,
    through?: ReadonlySet<number>,
  ): Obstacle | null {
    const ray = new THREE.Ray(from, direction);
    const [a, b, c, point] = [0, 1, 2, 3].map(() => new THREE.Vector3());
    let best = far;
    let found = -1;
    const look = (triangle: number) => {
      const element = this.elements[triangle];
      if (element !== null && through?.has(element)) return;
      this.corners(triangle, a, b, c);
      if (!ray.intersectTriangle(a, b, c, false, point)) return;
      const distance = point.distanceTo(from);
      if (distance < best) [best, found] = [distance, triangle];
    };
    this.wide.forEach(look);
    this.follow(from, direction, () => best, look);
    if (found < 0) return null;
    this.corners(found, a, b, c);
    const normal = new THREE.Triangle(a, b, c).getNormal(new THREE.Vector3());
    return { distance: best, normal, element: this.elements[found] };
  }

  /** Each triangle as three points, for those who need them all. */
  each(
    use: (a: THREE.Vector3, b: THREE.Vector3, c: THREE.Vector3) => void,
    but?: ReadonlySet<number>,
  ) {
    const [a, b, c] = [0, 1, 2].map(() => new THREE.Vector3());
    for (let i = 0; i < this.elements.length; i++) {
      if (but?.has(this.elements[i] ?? -1)) continue;
      this.corners(i, a, b, c);
      use(a, b, c);
    }
  }

  private corners(i: number, a: THREE.Vector3, b: THREE.Vector3, c: THREE.Vector3) {
    a.fromArray(this.points, i * 9);
    b.fromArray(this.points, i * 9 + 3);
    c.fromArray(this.points, i * 9 + 6);
  }

  private sort(triangle: number) {
    const own = this.points.slice(triangle * 9, triangle * 9 + 9);
    const cellsOf = (axis: number) => {
      const values = [own[axis], own[axis + 3], own[axis + 6]];
      return [Math.floor(Math.min(...values) / CELL), Math.floor(Math.max(...values) / CELL)];
    };
    const [[x0, x1], [z0, z1]] = [cellsOf(0), cellsOf(2)];
    if ((x1 - x0 + 1) * (z1 - z0 + 1) > WIDE) return void this.wide.push(triangle);
    for (let x = x0; x <= x1; x++)
      for (let z = z0; z <= z1; z++) {
        const key = `${x} ${z}`;
        const cell = this.cells.get(key);
        if (cell) cell.push(triangle);
        else this.cells.set(key, [triangle]);
      }
  }

  /** The cells under the ray, one after the other, as long as they may hold something nearer. */
  private follow(
    from: THREE.Vector3,
    direction: THREE.Vector3,
    best: () => number,
    look: (triangle: number) => void,
  ) {
    let [x, z] = [Math.floor(from.x / CELL), Math.floor(from.z / CELL)];
    const axis = (start: number, way: number, cell: number) => ({
      step: Math.sign(way),
      next: way === 0 ? Infinity : ((cell + (way > 0 ? 1 : 0)) * CELL - start) / way,
      each: way === 0 ? Infinity : CELL / Math.abs(way),
    });
    const [i, k] = [axis(from.x, direction.x, x), axis(from.z, direction.z, z)];
    const end = Math.min(best(), 200);
    for (let travelled = 0; travelled <= Math.min(best(), end);) {
      this.cells.get(`${x} ${z}`)?.forEach(look);
      travelled = Math.min(i.next, k.next);
      if (travelled === Infinity) return; // straight up or down: one cell is enough
      if (i.next < k.next) [x, i.next] = [x + i.step, i.next + i.each];
      else [z, k.next] = [z + k.step, k.next + k.each];
    }
  }
}
