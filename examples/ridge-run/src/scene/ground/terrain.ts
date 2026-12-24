// The mountain, cut in tiles so that the ones out of view cost nothing.
import * as THREE from "three/webgpu";
import type { Track } from "../../sim/track";
import { gridGeometry } from "../gridGeometry";

const TILE = 128; // cells

export function buildTerrain(track: Track, material: THREE.Material): THREE.Mesh[] {
  const tiles: THREE.Mesh[] = [];
  for (let row = 0; row < track.grid - 1; row += TILE) {
    for (let col = 0; col < track.grid - 1; col += TILE)
      tiles.push(buildTile(track, row, col, material));
  }
  return tiles;
}

function buildTile(track: Track, row0: number, col0: number, material: THREE.Material) {
  const { grid, cell, heights, distance } = track;
  const rows = Math.min(TILE, grid - 1 - row0) + 1;
  const cols = Math.min(TILE, grid - 1 - col0) + 1;
  const position = (i: number) => (i - (grid - 1) / 2) * cell;
  // columns from the right: the faces look up
  const at = (row: number, col: number) => (row0 + row) * grid + col0 + (cols - 1 - col);
  const geometry = gridGeometry(rows, cols, (row, col) => {
    const i = at(row, col);
    return [position(i % grid), heights[i], position(row0 + row)];
  });
  const normals = new Float32Array(rows * cols * 3);
  const toRoad = new Float32Array(rows * cols);
  for (let k = 0; k < rows * cols; k++) {
    const i = at(Math.floor(k / cols), k % cols);
    normals.set(slopeNormal(track, i), k * 3);
    toRoad[k] = distance[i];
  }
  geometry.setAttribute("normal", new THREE.BufferAttribute(normals, 3));
  geometry.setAttribute("toRoad", new THREE.BufferAttribute(toRoad, 1));
  const mesh = new THREE.Mesh(geometry, material);
  mesh.receiveShadow = true;
  return mesh;
}

/** From the whole heightfield, so that no seam shows between two tiles. */
function slopeNormal({ grid, cell, heights }: Track, i: number) {
  const row = Math.floor(i / grid);
  const col = i % grid;
  const h = (r: number, c: number) =>
    heights[Math.max(0, Math.min(grid - 1, r)) * grid + Math.max(0, Math.min(grid - 1, c))];
  const dx = h(row, col - 1) - h(row, col + 1);
  const dz = h(row - 1, col) - h(row + 1, col);
  const length = Math.hypot(dx, 2 * cell, dz);
  return [dx / length, (2 * cell) / length, dz / length];
}
