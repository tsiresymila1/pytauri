// The pines: one instanced mesh per tile, so the tiles out of view cost nothing.
import * as THREE from "three/webgpu";
import { mergeGeometries } from "three/addons/utils/BufferGeometryUtils.js";
import type { Track } from "../sim/track";
import { flatMaterial } from "./quads";

const TILE = 128; // metres

export function buildTrees(track: Track): THREE.InstancedMesh[] {
  const pine = pineGeometry();
  const material = flatMaterial();
  return groupByTile(track).map((ids) => {
    const mesh = new THREE.InstancedMesh(pine, material, ids.length);
    ids.forEach((id, slot) => mesh.setMatrixAt(slot, placeTree(track.trees, id)));
    mesh.computeBoundingSphere();
    mesh.castShadow = true;
    return mesh;
  });
}

function groupByTile({ trees, treeCount }: Track): number[][] {
  const tiles = new Map<string, number[]>();
  for (let id = 0; id < treeCount; id++) {
    const key = `${Math.floor(trees[id * 4] / TILE)},${Math.floor(trees[id * 4 + 2] / TILE)}`;
    const tile = tiles.get(key);
    if (tile) tile.push(id);
    else tiles.set(key, [id]);
  }
  return [...tiles.values()];
}

const dummy = new THREE.Object3D();

function placeTree(trees: Float32Array, id: number) {
  const [x, y, z, scale] = trees.subarray(id * 4, id * 4 + 4);
  dummy.position.set(x, y, z);
  dummy.rotation.y = id; // any angle: no two neighbours look the same
  dummy.scale.setScalar(scale);
  dummy.updateMatrix();
  return dummy.matrix;
}

function pineGeometry() {
  return mergeGeometries([
    paint(new THREE.CylinderGeometry(0.18, 0.28, 1.6, 5, 1, true).translate(0, 0.8, 0), 0x5c4232),
    paint(new THREE.ConeGeometry(1.9, 3.4, 6, 1, true).translate(0, 2.9, 0), 0x3d5a3c),
    paint(new THREE.ConeGeometry(1.35, 3, 6, 1, true).translate(0, 4.9, 0), 0x4a6b43),
  ]);
}

function paint(geometry: THREE.BufferGeometry, hex: number) {
  const { r, g, b } = new THREE.Color(hex);
  const count = geometry.attributes.position.count;
  const colors = Array.from({ length: count }, () => [r, g, b]).flat();
  geometry.setAttribute("color", new THREE.Float32BufferAttribute(colors, 3));
  return geometry.deleteAttribute("uv");
}
