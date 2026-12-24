// Finds the rooms: on each storey, the walls are drawn on a grid as an architect would cut
// them, and what the outside cannot reach is a room. Works for files that do not list them.
import * as THREE from "three/webgpu";
import { elementOf } from "./elementStates";
import type { Viewer } from "./viewer";

const CELL = 0.15; // metres
const CUT = 1.1; // metres over the floor: doors and windows close the room
const SMALL = 1.8; // m2: a cupboard, a shaft
const HIGH = 6; // metres: no ceiling above this is a courtyard
const [FREE, WALL, OUT] = [0, 1, 2];

/** Under the middle of the ceiling of each room. */
export function lampPlaces(viewer: Viewer, floors: number[]): THREE.Vector3[] {
  return floors.flatMap((floor) => {
    const grid = new Grid(viewer.box);
    drawWalls(viewer, floor + CUT, grid);
    return grid.rooms().flatMap(({ x, z }) => {
      const eye = new THREE.Vector3(x, floor + CUT, z);
      const up = new THREE.Raycaster(eye, new THREE.Vector3(0, 1, 0), 0, HIGH);
      const [ceiling] = up.intersectObject(viewer.model, true).filter((h) => h.object.visible);
      return ceiling ? [ceiling.point.clone().setY(ceiling.point.y - 0.25)] : [];
    });
  });
}

class Grid {
  private readonly wide: number;
  private readonly deep: number;
  private readonly cells: Uint8Array;
  private readonly box: THREE.Box3;

  constructor(box: THREE.Box3) {
    this.box = box.clone().expandByScalar(CELL * 3);
    this.wide = Math.ceil((this.box.max.x - this.box.min.x) / CELL);
    this.deep = Math.ceil((this.box.max.z - this.box.min.z) / CELL);
    this.cells = new Uint8Array(this.wide * this.deep);
  }

  /** A piece of wall, seen from above. */
  line(a: THREE.Vector3, b: THREE.Vector3) {
    const steps = Math.ceil((Math.hypot(b.x - a.x, b.z - a.z) / CELL) * 2) + 1;
    for (let i = 0; i <= steps; i++) {
      const x = Math.floor((a.x + ((b.x - a.x) * i) / steps - this.box.min.x) / CELL);
      const z = Math.floor((a.z + ((b.z - a.z) * i) / steps - this.box.min.z) / CELL);
      if (x >= 0 && z >= 0 && x < this.wide && z < this.deep) this.cells[z * this.wide + x] = WALL;
    }
  }

  /** The point of each room that is the furthest from its walls. */
  rooms() {
    this.fill(0);
    const far = this.distances();
    const found: { x: number; z: number }[] = [];
    for (let start = 0; start < this.cells.length; start++) {
      if (this.cells[start] !== FREE) continue;
      const room = this.fill(start);
      if (room.length * CELL * CELL < SMALL) continue;
      const best = room.reduce((a, b) => (far[b] > far[a] ? b : a));
      found.push({
        x: this.box.min.x + ((best % this.wide) + 0.5) * CELL,
        z: this.box.min.z + (Math.floor(best / this.wide) + 0.5) * CELL,
      });
    }
    return found;
  }

  /** All the free cells around this one. */
  private fill(start: number): number[] {
    const done = [start];
    this.cells[start] = OUT;
    for (let k = 0; k < done.length; k++)
      for (const next of this.around(done[k]))
        if (this.cells[next] === FREE) {
          this.cells[next] = OUT;
          done.push(next);
        }
    return done;
  }

  private around(cell: number) {
    const x = cell % this.wide;
    const near = [cell - this.wide, cell + this.wide];
    if (x > 0) near.push(cell - 1);
    if (x < this.wide - 1) near.push(cell + 1);
    return near.filter((c) => c >= 0 && c < this.cells.length);
  }

  private distances() {
    const far = new Float32Array(this.cells.length).fill(1e6);
    const queue: number[] = [];
    this.cells.forEach((cell, i) => {
      if (cell === FREE) return;
      far[i] = 0;
      queue.push(i);
    });
    for (let k = 0; k < queue.length; k++)
      for (const next of this.around(queue[k]))
        if (far[next] > far[queue[k]] + 1) {
          far[next] = far[queue[k]] + 1;
          queue.push(next);
        }
    return far;
  }
}

/** Where the triangles cross a height. */
function drawWalls({ model, states }: Viewer, height: number, grid: Grid) {
  const corners = [0, 1, 2].map(() => new THREE.Vector3());
  model.updateMatrixWorld(true);
  model.traverse((o) => {
    if (!(o instanceof THREE.Mesh) || !o.visible) return;
    const { position } = o.geometry.attributes;
    const { index } = o.geometry;
    const at = (i: number) => (index ? index.getX(i) : i);
    for (let i = 0; i < (index ? index.count : position.count); i += 3) {
      const element = elementOf(o, at(i));
      if (element !== null && !states.isShown(element)) continue;
      corners.forEach((c, k) =>
        c.fromBufferAttribute(position, at(i + k)).applyMatrix4(o.matrixWorld),
      );
      const cut = corners.flatMap((a, k) => {
        const b = corners[(k + 1) % 3];
        if (a.y < height === b.y < height) return [];
        return [a.clone().lerp(b, (height - a.y) / (b.y - a.y))];
      });
      if (cut.length === 2) grid.line(cut[0], cut[1]);
    }
  });
}
