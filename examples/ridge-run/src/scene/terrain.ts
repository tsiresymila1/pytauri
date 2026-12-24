// The ground: the heightfield of the track, coloured by height and slope.
import * as THREE from "three/webgpu";
import type { Track } from "../sim/track";
import { flatMaterial, QuadBuilder } from "./quads";

const GRASS = new THREE.Color(0x71804a);
const DRY = new THREE.Color(0xb19a5e);
const ROCK = new THREE.Color(0x8b7a70);

export function buildTerrain({ grid, cell, heights }: Track) {
  const ground = new QuadBuilder();
  const inside = (i: number) => Math.max(0, Math.min(grid - 1, i));
  const height = (row: number, col: number) => heights[inside(row) * grid + inside(col)];
  const position = (i: number) => (i - (grid - 1) / 2) * cell;
  for (let row = 0; row < grid; row++) {
    for (let col = 0; col < grid; col++) {
      const y = height(row, col);
      const slope =
        Math.hypot(
          height(row, col + 1) - height(row, col - 1),
          height(row + 1, col) - height(row - 1, col),
        ) /
        (2 * cell);
      const noise = ((row * 7919 + col * 104729) % 97) / 97 - 0.5;
      ground.vertex([position(col), y, position(row)], groundColor(y, slope, noise));
      if (row < grid - 1 && col < grid - 1) {
        const i = row * grid + col;
        ground.triangle(i, i + grid, i + 1);
        ground.triangle(i + 1, i + grid, i + grid + 1);
      }
    }
  }
  return ground.build(flatMaterial());
}

const unit = (v: number) => Math.max(0, Math.min(1, v));

function groundColor(y: number, slope: number, noise: number) {
  return new THREE.Color()
    .lerpColors(GRASS, DRY, unit((y - 40) / 90))
    .lerp(ROCK, unit((slope - 0.35) * 3))
    .offsetHSL(0, 0, noise * 0.035);
}
