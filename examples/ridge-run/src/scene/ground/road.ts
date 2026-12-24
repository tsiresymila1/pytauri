// The road: one strip along the centre line, with pavements in the town.
import * as THREE from "three/webgpu";
import { besideRoad, inTown, RAIL, ROAD, type Track } from "../../sim/track";
import type { Assets } from "../assets";
import { gridGeometry } from "../gridGeometry";
import { roadMaterial } from "./roadMaterial";

const KERB = 0.13; // metres

type Point = [offset: number, height: number];

/** Half of the road, from the outside: metres from the centre, height. */
const MOUNTAIN: Point[] = [
  [RAIL + 3.2, -2.4],
  [RAIL + 1, -0.12],
  [ROAD + 0.34, -0.03],
  [ROAD + 0.3, -0.03],
  [ROAD / 2, 0],
];
const TOWN: Point[] = [
  [RAIL + 5.4, KERB],
  [RAIL + 1, KERB],
  [ROAD + 0.34, KERB],
  [ROAD + 0.3, 0],
  [ROAD / 2, 0],
];

/** The same on both sides, from left to right. */
const across = (half: Point[]): Point[] => [
  ...half,
  ...[...half].reverse().map(([o, h]): Point => [-o, h]),
];
const PROFILES = { mountain: across(MOUNTAIN), town: across(TOWN) };

export function buildRoad(track: Track, assets: Assets) {
  const { n, step } = track;
  const cols = PROFILES.town.length;
  const profile = (row: number, col: number) =>
    PROFILES[inTown(track, row % n) ? "town" : "mountain"][col];
  const geometry = gridGeometry(n + 1, cols, (row, col) =>
    besideRoad(track, row % n, ...profile(row, col)),
  );
  const place = new Float32Array((n + 1) * cols * 2); // metres from the centre, along the road
  for (let i = 0; i < (n + 1) * cols; i++) {
    const row = Math.floor(i / cols);
    place.set([profile(row, i % cols)[0], row * step], i * 2);
  }
  geometry.setAttribute("uv", new THREE.BufferAttribute(place, 2));
  const mesh = new THREE.Mesh(geometry, roadMaterial(track, assets));
  mesh.receiveShadow = true;
  return mesh;
}
