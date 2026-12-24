// The binary track of `track_load`, read in place (no copy, no JSON).

export type Track = {
  n: number; // points of the centre line, closed
  road: Float32Array; // x, y, z
  tangent: Float32Array; // x, y, z: unit in the horizontal plane, y = grade
  curvature: Float32Array; // 1 / m, positive turning left
  step: number; // metres between two points
  grid: number;
  cell: number;
  heights: Float32Array;
  trees: Float32Array; // x, y, z, scale
  treeCount: number;
};

export const ROAD = 6; // half width of the asphalt
export const RAIL = 8.4; // distance of the guard rails

export function parseTrack(buffer: ArrayBuffer): Track {
  const [n, grid, treeCount] = new Uint32Array(buffer, 0, 3);
  const cell = new Float32Array(buffer, 12, 1)[0];
  const road = new Float32Array(buffer, 16, n * 3);
  const heights = new Float32Array(buffer, 16 + n * 12, grid * grid);
  const trees = new Float32Array(buffer, 16 + n * 12 + grid * grid * 4, treeCount * 4);
  const tangent = new Float32Array(n * 3);
  const curvature = new Float32Array(n);
  let length = 0;
  for (let i = 0; i < n; i++) {
    const a = ((i + n - 1) % n) * 3;
    const b = ((i + 1) % n) * 3;
    const dx = road[b] - road[a];
    const dz = road[b + 2] - road[a + 2];
    const d = Math.hypot(dx, dz);
    tangent[i * 3] = dx / d;
    tangent[i * 3 + 1] = (road[b + 1] - road[a + 1]) / d;
    tangent[i * 3 + 2] = dz / d;
    length += d / 2;
  }
  const step = length / n;
  for (let i = 0; i < n; i++) {
    const a = ((i + n - 1) % n) * 3;
    const b = ((i + 1) % n) * 3;
    const cross = tangent[a + 2] * tangent[b] - tangent[a] * tangent[b + 2];
    curvature[i] = Math.asin(Math.max(-1, Math.min(1, cross))) / (2 * step);
  }
  return { n, road, tangent, curvature, step, grid, cell, heights, trees, treeCount };
}
