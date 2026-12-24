// The guard rails: a folded steel band on both sides, and its posts.
import * as THREE from "three/webgpu";
import { texture, uv, vec3 } from "three/tsl";
import { besideRoad, RAIL, type Track } from "../sim/track";
import type { Assets } from "./assets";
import { gridGeometry } from "./gridGeometry";

/** The fold, from the bottom: height, depth towards the road. */
const FOLD = [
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

export function buildRails(track: Track, assets: Assets) {
  const steel = steelMaterial(assets);
  return [band(track, 1, steel), band(track, -1, steel), posts(track, steel)];
}

function band(track: Track, side: number, material: THREE.Material) {
  const geometry = gridGeometry(track.n + 1, FOLD.length, (row, col) => {
    const [height, depth] = FOLD[col];
    return besideRoad(track, row % track.n, side * (RAIL - depth), height);
  });
  const place = new Float32Array((track.n + 1) * FOLD.length * 2);
  for (let i = 0; i < place.length / 2; i++)
    place.set([FOLD[i % FOLD.length][0], (Math.floor(i / FOLD.length) * track.step) / 3], i * 2);
  geometry.setAttribute("uv", new THREE.BufferAttribute(place, 2));
  const mesh = new THREE.Mesh(geometry, material);
  mesh.castShadow = mesh.receiveShadow = true;
  return mesh;
}

function posts(track: Track, material: THREE.Material) {
  const mesh = new THREE.InstancedMesh(
    new THREE.BoxGeometry(0.1, 1.1, 0.14),
    material,
    track.n * 2,
  );
  const place = new THREE.Object3D();
  for (let i = 0; i < track.n * 2; i++) {
    const point = i >> 1;
    place.position.set(...besideRoad(track, point, (i % 2 ? 1 : -1) * (RAIL + 0.06), 0.24));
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
