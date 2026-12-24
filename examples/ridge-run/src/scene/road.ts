// The road: asphalt, lines, kerbs and gravel, as bands of colour side by side.
import * as THREE from "three/webgpu";
import { besideRoad, RAIL, ROAD, type Track } from "../sim/track";
import { QuadBuilder } from "./quads";

const ASPHALT = new THREE.Color(0x4a4a50);
const LINE = new THREE.Color(0xe9e2d2);
const GRAVEL = new THREE.Color(0x9c8a6c);
const KERB = new THREE.Color(0x1f7a78);

/** Edges in metres left of the centre, how far each one drops, the colour at point `i`. */
type Band = {
  left: number;
  right: number;
  dropLeft?: number;
  dropRight?: number;
  paint: (i: number) => THREE.Color;
};

export function buildRoad(track: Track) {
  const { n, curvature } = track;
  const kerb = (i: number) => (Math.abs(curvature[i]) > 0.012 ? (i % 2 ? KERB : LINE) : ASPHALT);
  const dashes = (i: number) => (i % 4 < 2 ? LINE : ASPHALT);
  const gravel = () => GRAVEL;
  const asphalt = () => ASPHALT;
  const line = () => LINE;
  const bands: Band[] = [
    { left: RAIL + 2.5, right: RAIL + 0.6, dropLeft: 2.2, dropRight: 0.1, paint: gravel },
    { left: RAIL + 0.6, right: ROAD, dropLeft: 0.1, paint: gravel },
    { left: ROAD, right: ROAD - 0.6, paint: kerb },
    { left: ROAD - 0.6, right: ROAD - 0.75, paint: line },
    { left: ROAD - 0.75, right: 0.08, paint: asphalt },
    { left: 0.08, right: -0.08, paint: dashes },
    { left: -0.08, right: 0.75 - ROAD, paint: asphalt },
    { left: 0.75 - ROAD, right: 0.6 - ROAD, paint: line },
    { left: 0.6 - ROAD, right: -ROAD, paint: kerb },
    { left: -ROAD, right: -RAIL - 0.6, dropRight: 0.1, paint: gravel },
    { left: -RAIL - 0.6, right: -RAIL - 2.5, dropLeft: 0.1, dropRight: 2.2, paint: gravel },
  ];
  const road = new QuadBuilder();
  for (let i = 0; i < n; i++) {
    const next = (i + 1) % n;
    for (const { left, right, dropLeft = 0, dropRight = 0, paint } of bands) {
      road.quad(
        [
          besideRoad(track, i, left, -dropLeft),
          besideRoad(track, i, right, -dropRight),
          besideRoad(track, next, left, -dropLeft),
          besideRoad(track, next, right, -dropRight),
        ],
        paint(i),
      );
    }
  }
  return road.build(new THREE.MeshStandardNodeMaterial({ vertexColors: true, roughness: 0.9 }));
}
