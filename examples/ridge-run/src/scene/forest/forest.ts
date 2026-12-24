// The firs, instanced by tile, with fewer branches in the distance.
import * as THREE from "three/webgpu";
import {
  hash,
  instanceIndex,
  mix,
  normalLocal,
  positionView,
  texture,
  transformNormalToView,
  uv,
} from "three/tsl";
import type { Track } from "../../sim/track";
import type { Assets } from "../assets";
import { firGeometry } from "./firGeometry";

const TILE = 96; // metres
const NEAR = 130; // metres: closer than this, the detailed tree

export class Forest {
  readonly group = new THREE.Group();
  private readonly tiles: { center: THREE.Vector3; near: THREE.Object3D; far: THREE.Object3D }[];

  constructor(track: Track, assets: Assets) {
    const detailed = firGeometry(24, 9);
    const simple = firGeometry(13, 6);
    const material = firMaterial(assets);
    this.tiles = groupByTile(track).map((ids) => {
      const near = plant(track.trees, ids, detailed, material);
      const far = plant(track.trees, ids, simple, material);
      this.group.add(near, far);
      return { center: near.boundingSphere!.center, near, far };
    });
  }

  /** Choose the detail of each tile for this camera. */
  update(camera: THREE.Vector3) {
    for (const { center, near, far } of this.tiles) {
      near.visible = center.distanceTo(camera) < NEAR;
      far.visible = !near.visible;
    }
  }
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

function plant(
  trees: Float32Array,
  ids: number[],
  geometry: THREE.BufferGeometry,
  material: THREE.Material,
) {
  const mesh = new THREE.InstancedMesh(geometry, material, ids.length);
  const place = new THREE.Object3D();
  ids.forEach((id, slot) => {
    const [x, y, z, scale] = trees.subarray(id * 4, id * 4 + 4);
    place.position.set(x, y, z);
    place.rotation.y = id; // any angle: no two neighbours look the same
    place.scale.set(scale * 0.9, scale, scale * 0.9);
    place.updateMatrix();
    mesh.setMatrixAt(slot, place.matrix);
  });
  mesh.computeBoundingSphere();
  mesh.castShadow = mesh.receiveShadow = true;
  return mesh;
}

function firMaterial({ firTwigs }: Assets) {
  const material = new THREE.MeshStandardNodeMaterial({
    side: THREE.DoubleSide,
    roughness: 0.8,
    alphaTest: 0.3,
  });
  const twig = texture(firTwigs, uv());
  const shade = mix(0.75, 1.35, hash(instanceIndex));
  material.colorNode = twig.rgb.mul(shade);
  // needles thinner than a pixel average out to nothing far away: thicken them
  material.opacityNode = twig.a.mul(positionView.z.negate().div(45).add(1).min(4));
  // the back of a branch is lit like its front
  material.normalNode = transformNormalToView(normalLocal);
  return material;
}
