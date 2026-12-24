// Finds the rooms: on each storey, the walls are drawn on a grid as an architect would cut
// them, and what the outside cannot reach is a room. Works for files that do not list them.
import * as THREE from "three/webgpu";
import type { Triangles } from "./triangles";
import type { Viewer } from "./viewer";

const CELL = 0.15; // metres
const CUT = 1.1; // metres over the floor: doors and windows close the room
const SMALL = 1.8; // m2: a cupboard, a shaft
const APART = 3.8; // metres between two lamps of a room
const ALONG_WALL = 0.9; // metres: closer to a wall, a second lamp is of no use
const HIGH = 6; // metres: no ceiling above this is a courtyard
const UP = new THREE.Vector3(0, 1, 0);
const [FREE, WALL, OUT] = [0, 1, 2];

/** Under the middle of the ceiling of each room. */
export function lampPlaces(viewer: Viewer, floors: number[]): THREE.Vector3[] {
  return floors.flatMap((floor) => {
    const grid = new Grid(viewer.box);
    drawWalls(viewer.triangles, floor + CUT, grid);
    return grid.rooms().flatMap(({ x, z }) => {
      const eye = new THREE.Vector3(x, floor + CUT, z);
      const ceiling = viewer.triangles.hit(eye, UP, HIGH);
      return ceiling ? [eye.setY(eye.y + ceiling.distance - 0.25)] : [];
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

  /** For each room, points far from its walls: one, or several when it is large. */
  rooms() {
    this.fill(0);
    const far = this.distances();
    const found: { x: number; z: number }[] = [];
    for (let start = 0; start < this.cells.length; start++) {
      if (this.cells[start] !== FREE) continue;
      const room = this.fill(start);
      if (room.length * CELL * CELL >= SMALL) found.push(...this.spread(room, far));
    }
    return found;
  }

  /** The most open point first, then others that the first ones do not reach. */
  private spread(room: number[], far: Float32Array) {
    const points: { x: number; z: number }[] = [];
    for (const cell of room.sort((a, b) => far[b] - far[a])) {
      if (points.length && far[cell] * CELL < ALONG_WALL) break;
      const x = this.box.min.x + ((cell % this.wide) + 0.5) * CELL;
      const z = this.box.min.z + (Math.floor(cell / this.wide) + 0.5) * CELL;
      if (points.every((p) => Math.hypot(p.x - x, p.z - z) > APART)) points.push({ x, z });
    }
    return points;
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
function drawWalls(triangles: Triangles, height: number, grid: Grid) {
  triangles.each((...corners) => {
    const cut = corners.flatMap((a, k) => {
      const b = corners[(k + 1) % 3];
      if (a.y < height === b.y < height) return [];
      return [a.clone().lerp(b, (height - a.y) / (b.y - a.y))];
    });
    if (cut.length === 2) grid.line(cut[0], cut[1]);
  });
}
