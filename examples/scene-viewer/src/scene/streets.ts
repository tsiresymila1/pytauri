// Pieces of a street, and a neighbourhood made of them: a building is seen in its place.
import * as THREE from "three/webgpu";
import { canMove } from "./life";
import { type Placed, placed } from "./placed";
import type { Viewer } from "./viewer";

export const STREET = "street:";
export const STREETS: Record<string, string> = {
  "street:road": "Street",
  "street:crossing": "Crossing",
};
export const isStreet = (kind: string) => kind.startsWith(STREET);

const LONG = 10; // metres: a piece of street
const ROAD = 6.4; // metres wide
const WALK = 2.2; // the pavement on each side
const KERB = 0.13;
const HALF = ROAD / 2 + WALK;

/** It goes along x. */
export function streetMeshes(kind: string): THREE.Mesh[] {
  const box = (x: number, y: number, z: number, wide: number, high: number, deep: number) =>
    new THREE.BoxGeometry(wide, high, deep).translate(x, y + high / 2, z);
  const mesh = (color: number, roughness: number, ...boxes: THREE.BoxGeometry[]) =>
    boxes.map((b) => new THREE.Mesh(b, new THREE.MeshStandardMaterial({ color, roughness })));
  if (kind === "street:crossing") {
    const all = 2 * HALF;
    const stripes = [-1, 1].flatMap((side) =>
      Array.from({ length: 7 }, (_, i) =>
        box(side * (HALF - 0.9), 0.021, (i - 3) * 0.9, 1.8, 0.004, 0.45),
      ),
    );
    return [
      ...mesh(0x3a3d40, 0.95, box(0, 0, 0, all, 0.02, all)),
      ...mesh(0xe6e6e0, 0.8, ...stripes),
    ];
  }
  const dashes = [-1, 1].map((side) => box((side * LONG) / 4, 0.021, 0, 2.6, 0.004, 0.12));
  const pavements = [-1, 1].map((side) =>
    box(0, 0, side * (ROAD / 2 + WALK / 2), LONG, KERB, WALK - 0.3),
  );
  const kerbs = [-1, 1].map((side) => box(0, 0, side * (ROAD / 2 + 0.1), LONG, KERB + 0.01, 0.2));
  return [
    ...mesh(0x3a3d40, 0.95, box(0, 0, 0, LONG, 0.02, ROAD)),
    ...mesh(0xe6e6e0, 0.8, ...dashes),
    ...mesh(0x9d9a92, 0.9, ...pavements),
    ...mesh(0xc3c0b8, 0.85, ...kerbs),
  ];
}

/** A street in front of the building, white neighbours, trees, and some life. */
export function neighbourhood(viewer: Viewer): Placed[] {
  const { box, triangles, ground } = viewer;
  const center = box.getCenter(new THREE.Vector3());
  const size = box.getSize(new THREE.Vector3());
  const floor = (x: number, z: number) => {
    const from = new THREE.Vector3(x, box.max.y + 5, z);
    const hit = triangles.hit(from, new THREE.Vector3(0, -1, 0));
    return hit ? from.y - hit.distance : ground;
  };
  const at = (x: number, z: number) => new THREE.Vector3(x, floor(x, z), z);
  const street = box.max.z + 9 + HALF; // the south side: where the sun and the camera are
  const pieces = 5;
  const xs = Array.from({ length: 2 * pieces + 1 }, (_, i) => center.x + (i - pieces) * LONG);
  const roads = xs.map((x) => placed("street:road", { position: at(x, street) }));

  const across = Math.max(14, size.x + 9);
  const spots = [
    [-1, 0],
    [1, 0],
    [-1, 1],
    [0, 1],
    [1, 1],
    [-2, 0],
    [2, 0],
  ];
  const blocks = spots.map(([column, row], i) => {
    const [wide, deep] = [
      across * (0.62 + chance(i) * 0.15),
      size.z * (0.8 + chance(i + 9) * 0.35),
    ];
    const high = Math.max(5.5, size.y * (0.6 + chance(i + 20) * 0.6));
    const z = row ? street + HALF + 7 + deep / 2 : center.z;
    return placed("shape:box:paint#e4e1d9", {
      position: at(center.x + column * across, z),
      size: new THREE.Vector3(wide, high, deep),
    });
  });
  const trees = xs
    .filter((_, i) => i % 2 === 0)
    .map((x, i) => {
      const big = 0.8 + chance(i + 40) * 0.3;
      const position = at(x + 2, street - HALF - 1.4);
      return placed("tree", { position, turn: i, size: new THREE.Vector3(big, big, big) });
    });
  const lamps = xs
    .filter((_, i) => i % 3 === 0)
    .map((x) => placed("street-lamp", { position: at(x, street - ROAD / 2 - 0.6) }));
  const [west, east] = [xs[0], xs.at(-1)!];
  const go = (kind: string, from: number, to: number, z: number) => {
    const way = [from, (from + to) / 2, to].map((x) =>
      at(x, z).setY(floor(x, z) + (kind === "car" ? 0.02 : KERB)),
    );
    return placed(kind, { position: way[0].clone(), way: canMove(kind) ? way : [] });
  };
  const near = street - ROAD / 2 - WALK / 2;
  const life = [
    go("car", west, east, street + ROAD / 4),
    go("car", east, west, street - ROAD / 4),
    go("person-walking", center.x - 9, center.x + 14, near),
    go("woman", center.x + 11, center.x - 12, near - 0.5),
    go("child", center.x - 8, center.x + 13, near + 0.6),
  ];
  return [...roads, ...blocks, ...trees, ...lamps, ...life];
}

/** The same each time. */
const chance = (i: number) => Math.abs(Math.sin(i * 12.9898 + 4.1) * 43758.5453) % 1;
