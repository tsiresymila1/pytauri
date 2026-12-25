// The binary track of `track_load`, read in place (no copy, no JSON).

export type Track = {
  n: number; // points of the centre line, closed
  road: Float32Array; // x, y, z
  tangent: Float32Array; // x, y, z: unit in the horizontal plane, y = grade
  curvature: Float32Array; // 1 / m, positive turning left
  step: number; // metres between two points
  length: number; // metres of a lap
  grid: number;
  cell: number;
  heights: Float32Array;
  distance: Float32Array; // metres to the road, same grid
  trees: Float32Array; // x, y, z, scale
  treeCount: number;
  town: Town;
};

export type Town = {
  start: number; // first point of the road in the town
  points: number;
  houses: Float32Array; // x, y, z, yaw, width, height, depth, tint
  houseCount: number;
};

export const ROAD = 6; // half width of the asphalt
export const RAIL = 8.4; // distance of the guard rails

/** The layout written by `pack()` in services/track.py. */
export function parseTrack(buffer: ArrayBuffer): Track {
  const [n, grid, treeCount, start, points, houseCount] = new Uint32Array(buffer, 0, 6);
  const cell = new Float32Array(buffer, 24, 1)[0];
  let at = 28;
  const floats = (count: number) => {
    const view = new Float32Array(buffer, at, count);
    at += view.byteLength;
    return view;
  };
  const road = floats(n * 3);
  const heights = floats(grid * grid);
  const distance = floats(grid * grid);
  const trees = floats(treeCount * 4);
  const town = { start, points, houses: floats(houseCount * 8), houseCount };
  const { tangent, length } = tangents(road, n);
  const step = length / n;
  const curvature = curvatures(tangent, n, step);
  return {
    n,
    road,
    tangent,
    curvature,
    step,
    length,
    grid,
    cell,
    heights,
    distance,
    trees,
    treeCount,
    town,
  };
}

/** The point `offset` metres left of the centre line at `i`, raised by `up`. */
export function besideRoad(
  { road, tangent }: Track,
  i: number,
  offset: number,
  up: number,
): [number, number, number] {
  const k = i * 3;
  return [road[k] + tangent[k + 2] * offset, road[k + 1] + up, road[k + 2] - tangent[k] * offset];
}

const before = (i: number, n: number) => ((i + n - 1) % n) * 3;
const after = (i: number, n: number) => ((i + 1) % n) * 3;

function tangents(road: Float32Array, n: number) {
  const tangent = new Float32Array(n * 3);
  let length = 0;
  for (let i = 0; i < n; i++) {
    const a = before(i, n);
    const b = after(i, n);
    const dx = road[b] - road[a];
    const dz = road[b + 2] - road[a + 2];
    const d = Math.hypot(dx, dz);
    tangent.set([dx / d, (road[b + 1] - road[a + 1]) / d, dz / d], i * 3);
    length += d / 2;
  }
  return { tangent, length };
}

function curvatures(tangent: Float32Array, n: number, step: number) {
  const curvature = new Float32Array(n);
  for (let i = 0; i < n; i++) {
    const a = before(i, n);
    const b = after(i, n);
    const cross = tangent[a + 2] * tangent[b] - tangent[a] * tangent[b + 2];
    curvature[i] = Math.asin(Math.max(-1, Math.min(1, cross))) / (2 * step);
  }
  return curvature;
}

/** Is this point of the road in the town? */
export const inTown = ({ town }: Track, index: number) =>
  index >= town.start && index < town.start + town.points;

/** Metres from `from` to `to` going forward, in [0, length). */
export function ahead({ length }: Track, from: number, to: number) {
  return (((to - from) % length) + length) % length;
}

/** The nearest point of the centre line. Only searched around `from`: a car does not jump. */
export function nearestPoint({ n, road }: Track, x: number, z: number, from: number, reach = 4) {
  let nearest = from;
  let best = Infinity;
  for (let k = -reach; k <= reach; k++) {
    const j = (from + k + n) % n;
    const d = (x - road[j * 3]) ** 2 + (z - road[j * 3 + 2]) ** 2;
    if (d < best) {
      best = d;
      nearest = j;
    }
  }
  return nearest;
}
