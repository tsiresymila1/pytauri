// The rails on both sides: folded steel in the mountain, a light barrier in the town.
import * as THREE from "three/webgpu";
import { texture, uv, vec3 } from "three/tsl";
import { besideRoad, RAIL, type Track } from "../sim/track";
import type { Assets } from "./assets";
import { gridGeometry } from "./gridGeometry";

type Profile = [height: number, depth: number][]; // from the bottom; depth towards the road

const FOLD: Profile = [
  [0.44, 0],
  [0.47, 0.03],
  [0.53, 0.08],
  [0.57, 0.08],
  [0.61, 0.01],
  [0.65, 0.01],
  [0.69, 0.08],
  [0.73, 0.08],
  [0.79, 0.03],
  [0.82, 0],
];
/** In the town, a lighter barrier: two bars. */
const bar = (height: number): Profile => [
  [height - 0.025, 0],
  [height, 0.03],
  [height + 0.025, 0],
];

type Stretch = { from: number; points: number }; // of the road

export function buildRails(track: Track, assets: Assets) {
  const { start, points } = track.town;
  const town = { from: start, points };
  const mountain = { from: start + points, points: track.n - points };
  const steel = steelMaterial(assets);
  const dark = new THREE.MeshStandardNodeMaterial({
    color: 0x24292b,
    roughness: 0.5,
    metalness: 0.5,
    side: THREE.DoubleSide,
  });
  const both = (stretch: Stretch, profile: Profile, material: THREE.Material) =>
    [1, -1].map((side) => band(track, stretch, side, profile, material));
  return [
    ...both(mountain, FOLD, steel),
    posts(track, mountain, 1, new THREE.BoxGeometry(0.1, 1.1, 0.14).translate(0, 0.24, 0), steel),
    ...both(town, bar(0.98), dark),
    ...both(town, bar(0.55), dark),
    posts(
      track,
      town,
      2,
      new THREE.CylinderGeometry(0.035, 0.035, 1, 8).translate(0, 0.5, 0),
      dark,
    ),
  ];
}

function band(
  track: Track,
  { from, points }: Stretch,
  side: number,
  profile: Profile,
  material: THREE.Material,
) {
  const cols = profile.length;
  const geometry = gridGeometry(points + 1, cols, (row, col) => {
    const [height, depth] = profile[col];
    return besideRoad(track, (from + row) % track.n, side * (RAIL - depth), height);
  });
  const place = new Float32Array((points + 1) * cols * 2);
  for (let i = 0; i < place.length / 2; i++)
    place.set([profile[i % cols][0], (Math.floor(i / cols) * track.step) / 3], i * 2);
  geometry.setAttribute("uv", new THREE.BufferAttribute(place, 2));
  const mesh = new THREE.Mesh(geometry, material);
  mesh.castShadow = mesh.receiveShadow = true;
  return mesh;
}

/** `each`: how many posts between two points of the road. */
function posts(
  track: Track,
  { from, points }: Stretch,
  each: number,
  shape: THREE.BufferGeometry,
  material: THREE.Material,
) {
  const mesh = new THREE.InstancedMesh(shape, material, points * each * 2);
  const place = new THREE.Object3D();
  for (let i = 0; i < mesh.count; i++) {
    const along = (i >> 1) / each;
    const point = (from + Math.floor(along)) % track.n;
    const offset = (i % 2 ? 1 : -1) * (RAIL + 0.06);
    const here = new THREE.Vector3(...besideRoad(track, point, offset, 0));
    const next = new THREE.Vector3(...besideRoad(track, (point + 1) % track.n, offset, 0));
    place.position.lerpVectors(here, next, along % 1);
    place.rotation.y = Math.atan2(track.tangent[point * 3], track.tangent[point * 3 + 2]);
    place.updateMatrix();
    mesh.setMatrixAt(i, place.matrix);
  }
  mesh.castShadow = mesh.receiveShadow = true;
  return mesh;
}

/** Galvanised steel, dirtied by the photo of the rock. */
function steelMaterial({ rock }: Assets) {
  const material = new THREE.MeshStandardNodeMaterial({ side: THREE.DoubleSide, metalness: 0.75 });
  const dirt = texture(rock.color, uv()).r;
  material.colorNode = vec3(dirt.mul(0.35).add(0.32));
  material.roughnessNode = dirt.mul(-0.4).add(0.68);
  return material;
}
