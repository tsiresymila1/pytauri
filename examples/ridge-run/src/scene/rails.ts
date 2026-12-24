// The guard rails on both sides of the road, and their posts.
import * as THREE from "three/webgpu";
import { besideRoad, RAIL, type Track } from "../sim/track";
import { flatMaterial, type Point, QuadBuilder } from "./quads";

const STEEL = new THREE.Color(0xd8d2c6);
const WOOD = new THREE.Color(0x6b4a34);
const POST_WIDTH = 0.2;

export function buildRails(track: Track) {
  const rails = new QuadBuilder();
  for (const side of [1, -1]) {
    for (let i = 0; i < track.n; i++) {
      const next = (i + 1) % track.n;
      const at = side * RAIL;
      rails.quad(
        [
          besideRoad(track, i, at, 0.5),
          besideRoad(track, i, at, 0.85),
          besideRoad(track, next, at, 0.5),
          besideRoad(track, next, at, 0.85),
        ],
        STEEL,
      );
      rails.quad(post(track, i, side * (RAIL + 0.08)), WOOD);
    }
  }
  const material = flatMaterial(0.6);
  material.side = THREE.DoubleSide;
  const mesh = rails.build(material);
  mesh.castShadow = true;
  return mesh;
}

function post(track: Track, i: number, offset: number): Point[] {
  const bottom = besideRoad(track, i, offset, -0.3);
  const top = besideRoad(track, i, offset, 0.8);
  const along = (p: Point): Point => [
    p[0] + track.tangent[i * 3] * POST_WIDTH,
    p[1],
    p[2] + track.tangent[i * 3 + 2] * POST_WIDTH,
  ];
  return [bottom, top, along(bottom), along(top)];
}
