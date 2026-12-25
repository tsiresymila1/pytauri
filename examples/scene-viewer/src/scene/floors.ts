// Where one can stand and go in a building: its floors and stairs, cut in small squares.
// Several floors may be over the same square. Made from the triangles only, so that it works
// for any file, whatever its stairs are called.

const CELL = 0.1; // metres
const HEAD = 1.75; // metres: under a door that is a little low
const STEP = 0.4; // metres, from a square to the next
const HIGH_STEP = 0.25; // metres: over this it is a stair taken from its side, if nothing else
const GAP = 5; // squares: between a stair and its floor, as they are often drawn
const THIN = 0.02; // metres: surfaces nearer than this are one
const BODY = 2; // squares between a shoulder and a wall
const EASY = 5; // squares: further from the walls is not better

export type Spot = { x: number; y: number; z: number };
export type Bounds = { min: Spot; max: Spot };
/** Three corners, nine numbers. */
export type EachTriangle = (use: (corners: ArrayLike<number>) => void) => void;
export type Reach = { cost: Float64Array; before: Int32Array };

const AROUND = [
  [1, 0],
  [-1, 0],
  [0, 1],
  [0, -1],
  [1, 1],
  [1, -1],
  [-1, 1],
  [-1, -1],
];

export class Floors {
  private readonly bounds: Bounds;
  private readonly wide: number;
  private readonly deep: number;
  /** The places over the square `i` are `first[i]` to `first[i + 1]`, from low to high. */
  private readonly first: Int32Array;
  private readonly square: Int32Array;
  private readonly height: Float32Array;
  /** Under the sky. */
  private readonly open: Uint8Array;
  /** Squares to the nearest wall or drop. */
  private readonly room: Uint8Array;

  /** `ground`: the height of the lawn, that is not among the triangles. */
  constructor(each: EachTriangle, bounds: Bounds, ground: number) {
    this.bounds = bounds;
    this.wide = Math.ceil((bounds.max.x - bounds.min.x) / CELL);
    this.deep = Math.ceil((bounds.max.z - bounds.min.z) / CELL);
    const columns: number[][] = Array.from({ length: this.wide * this.deep }, () => [
      ground,
      ground,
    ]);
    each((corners) => this.draw(corners, columns));

    const free = columns.map((column) =>
      gaps(column).filter(([top, above]) => above - top >= HEAD),
    );
    this.bridge(free);

    const [first, square, height, open] = [[0], [] as number[], [] as number[], [] as number[]];
    free.forEach((column, i) => {
      for (const [top, above] of column) {
        square.push(i);
        height.push(top);
        open.push(Number(above === Infinity));
      }
      first.push(square.length);
    });
    this.first = Int32Array.from(first);
    this.square = Int32Array.from(square);
    this.height = Float32Array.from(height);
    this.open = Uint8Array.from(open);
    this.room = this.measure();
  }

  spot(place: number): Spot {
    const i = this.square[place];
    return {
      x: this.bounds.min.x + ((i % this.wide) + 0.5) * CELL,
      y: this.height[place],
      z: this.bounds.min.z + (Math.floor(i / this.wide) + 0.5) * CELL,
    };
  }

  isOpen(place: number) {
    return this.open[place] === 1;
  }

  roomOf(place: number) {
    return this.room[place];
  }

  /** The place at this point; -1: there is none. */
  under({ x, y, z }: Spot): number {
    const [cx, cz] = this.cell(x, z);
    if (!this.isIn(cx, cz)) return -1;
    const i = cz * this.wide + cx;
    for (let p = this.first[i]; p < this.first[i + 1]; p++)
      if (Math.abs(this.height[p] - y) <= STEP) return p;
    return -1;
  }

  /** The places near a point, on the same floor, where one fits: the best first. A little
   * further, if there is more room to turn. */
  near({ x, y, z }: Spot, far: number): number[] {
    const [cx, cz] = this.cell(x, z);
    const reach = Math.ceil(far / CELL);
    const found: { place: number; worth: number }[] = [];
    for (let dz = -reach; dz <= reach; dz++)
      for (let dx = -reach; dx <= reach; dx++) {
        const away = Math.hypot(dx, dz);
        if (away > reach || !this.isIn(cx + dx, cz + dz)) continue;
        const i = (cz + dz) * this.wide + cx + dx;
        for (let p = this.first[i]; p < this.first[i + 1]; p++)
          if (Math.abs(this.height[p] - y) < 0.6 && this.room[p] >= BODY)
            found.push({
              place: p,
              worth: away - 2 * Math.min(EASY, this.room[p]) + 100 * Math.abs(this.height[p] - y),
            });
      }
    return found.sort((a, b) => a.worth - b.worth).map((f) => f.place);
  }

  /** All around, under the sky: where a visitor comes from. */
  edge(): number[] {
    const found: number[] = [];
    for (let place = 0; place < this.square.length; place++) {
      const [x, z] = [this.square[place] % this.wide, Math.floor(this.square[place] / this.wide)];
      const side = Math.min(x, z, this.wide - 1 - x, this.deep - 1 - z);
      if (side === BODY + 1 && this.open[place] && this.room[place] >= BODY) found.push(place);
    }
    return found;
  }

  /** The way from here to everywhere, in metres, rather in the middle of doors and corridors. */
  from(starts: number[]): Reach {
    const cost = new Float64Array(this.square.length).fill(Infinity);
    const before = new Int32Array(this.square.length).fill(-1);
    const heap = new Heap();
    for (const start of starts) {
      cost[start] = 0;
      heap.push(start, 0);
    }
    for (let next = heap.pop(); next; next = heap.pop()) {
      const [place, sofar] = next;
      if (sofar > cost[place]) continue;
      for (const [dx, dz] of AROUND) {
        const other = this.beside(place, dx, dz);
        if (other < 0 || this.room[other] < BODY) continue;
        const tight = EASY - Math.min(EASY, this.room[other]);
        const high = Math.abs(this.height[other] - this.height[place]) > HIGH_STEP ? 1 : 0;
        const total = sofar + CELL * Math.hypot(dx, dz) * (1 + 0.5 * tight) + high;
        if (total >= cost[other]) continue;
        cost[other] = total;
        before[other] = place;
        heap.push(other, total);
      }
    }
    return { cost, before };
  }

  /** From the start to this place. */
  way({ before }: Reach, to: number): number[] {
    const places = [to];
    while (before[places[places.length - 1]] >= 0) places.push(before[places[places.length - 1]]);
    return places.reverse();
  }

  private cell(x: number, z: number) {
    const { min } = this.bounds;
    return [Math.floor((x - min.x) / CELL), Math.floor((z - min.z) / CELL)];
  }

  private isIn(x: number, z: number) {
    return x >= 0 && z >= 0 && x < this.wide && z < this.deep;
  }

  /** One step in this direction; -1: a wall, or a drop. */
  private beside(place: number, dx: number, dz: number): number {
    const i = this.square[place];
    const [x, z] = [(i % this.wide) + dx, Math.floor(i / this.wide) + dz];
    if (!this.isIn(x, z)) return -1;
    const there = z * this.wide + x;
    for (let p = this.first[there]; p < this.first[there + 1]; p++)
      if (Math.abs(this.height[p] - this.height[place]) <= STEP) return p;
    return -1;
  }

  /** A foot passes over a small hole: put a place in each square of it. */
  private bridge(free: [number, number][][]) {
    const added: [number, [number, number]][] = [];
    const near = (i: number, y: number) => free[i].some(([top]) => Math.abs(top - y) <= STEP);
    for (const [dx, dz] of [AROUND[0], AROUND[2]])
      for (let z = 0; z < this.deep; z++)
        for (let x = 0; x < this.wide; x++)
          for (const [y] of free[z * this.wide + x]) {
            const hole: [number, [number, number]][] = [];
            for (let k = 1; k <= GAP + 1; k++) {
              if (!this.isIn(x + k * dx, z + k * dz)) break;
              const i = (z + k * dz) * this.wide + x + k * dx;
              if (near(i, y)) {
                added.push(...hole);
                break;
              }
              const over = free[i].find(([top, above]) => top < y && above >= y + HEAD);
              if (!over) break; // a wall
              hole.push([i, [y, over[1]]]);
            }
          }
    for (const [i, place] of added) if (!near(i, place[0])) free[i].push(place);
    for (const column of free) column.sort((a, b) => a[0] - b[0]);
  }

  private measure(): Uint8Array {
    const room = new Uint8Array(this.square.length).fill(255);
    const queue: number[] = [];
    for (let place = 0; place < room.length; place++)
      if (AROUND.some(([dx, dz]) => this.beside(place, dx, dz) < 0)) {
        room[place] = 0;
        queue.push(place);
      }
    for (let k = 0; k < queue.length; k++)
      for (const [dx, dz] of AROUND) {
        const other = this.beside(queue[k], dx, dz);
        if (other < 0 || room[other] <= room[queue[k]] + 1) continue;
        room[other] = room[queue[k]] + 1;
        queue.push(other);
      }
    return room;
  }

  /** In each square that the triangle crosses: from which height to which. */
  private draw(t: ArrayLike<number>, columns: number[][]) {
    const { min } = this.bounds;
    const at = (axis: number, corner: number) =>
      (t[corner * 3 + axis] - (axis ? min.z : min.x)) / CELL;
    const zs = [at(2, 0), at(2, 1), at(2, 2)];
    const whole = [0, 1, 2].map((k) => [at(0, k), t[k * 3 + 1], zs[k]]);
    const [z0, z1] = [Math.floor(Math.min(...zs)), Math.floor(Math.max(...zs))];
    for (let z = Math.max(0, z0); z <= Math.min(this.deep - 1, z1); z++) {
      const row = clip(clip(whole, 2, z, 1), 2, z + 1, -1);
      if (!row.length) continue;
      const xs = row.map((p) => p[0]);
      const [x0, x1] = [Math.floor(Math.min(...xs)), Math.floor(Math.max(...xs))];
      for (let x = Math.max(0, x0); x <= Math.min(this.wide - 1, x1); x++) {
        const piece = clip(clip(row, 0, x, 1), 0, x + 1, -1);
        if (!piece.length) continue;
        const ys = piece.map((p) => p[1]);
        columns[z * this.wide + x].push(Math.min(...ys), Math.max(...ys));
      }
    }
  }
}

/** The free heights of a column of low, high, low, high...: from a top to what is above. */
function gaps(column: number[]): [number, number][] {
  const solid: [number, number][] = [];
  for (let k = 0; k < column.length; k += 2) solid.push([column[k], column[k + 1]]);
  solid.sort((a, b) => a[0] - b[0]);
  const free: [number, number][] = [];
  let top = solid[0][1];
  for (const [low, high] of solid) {
    if (low > top + THIN) free.push([top, low]);
    top = Math.max(top, high);
  }
  return [...free, [top, Infinity]];
}

/** What is on one side of a line, of a flat shape. */
function clip(shape: number[][], axis: number, limit: number, side: 1 | -1): number[][] {
  const kept: number[][] = [];
  for (let k = 0; k < shape.length; k++) {
    const [a, b] = [shape[k], shape[(k + 1) % shape.length]];
    const [da, db] = [(a[axis] - limit) * side, (b[axis] - limit) * side];
    if (da >= 0) kept.push(a);
    if (da > 0 !== db > 0 && da !== db) {
      const part = da / (da - db);
      if (part > 0 && part < 1) kept.push(a.map((v, i) => v + (b[i] - v) * part));
    }
  }
  return kept;
}

/** The nearest first. */
class Heap {
  private readonly items: [number, number][] = [];

  push(place: number, cost: number) {
    const { items } = this;
    let i = items.push([place, cost]) - 1;
    for (let up = (i - 1) >> 1; i > 0 && items[up][1] > items[i][1]; up = (i - 1) >> 1) {
      [items[up], items[i]] = [items[i], items[up]];
      i = up;
    }
  }

  pop(): [number, number] | undefined {
    const { items } = this;
    const top = items[0];
    const last = items.pop();
    if (!items.length || !last) return top;
    items[0] = last;
    for (let i = 0; ;) {
      const [l, r] = [2 * i + 1, 2 * i + 2];
      let least = i;
      if (l < items.length && items[l][1] < items[least][1]) least = l;
      if (r < items.length && items[r][1] < items[least][1]) least = r;
      if (least === i) return top;
      [items[least], items[i]] = [items[i], items[least]];
      i = least;
    }
  }
}
