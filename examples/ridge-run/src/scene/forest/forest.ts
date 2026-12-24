// The firs, instanced by tile. The further a tile, the simpler its trees.
import * as THREE from "three/webgpu";
import {
  attribute,
  float,
  hash,
  instanceIndex,
  mix,
  normalLocal,
  positionLocal,
  positionView,
  step,
  texture,
  transformNormalToView,
  uniform,
  uv,
  vec3,
} from "three/tsl";
import type { Track } from "../../sim/track";
import type { Assets } from "../assets";
import { skyLight } from "../daylight";
import { firGeometry } from "./firGeometry";
import { impostorGeometry, photographFir } from "./impostor";

const TILE = 64; // metres
const DETAILED = 50; // metres from the camera to the middle of the tile
const PICTURES = 100; // metres from the camera to a tree: further, its picture
const SHADOWS = 85;

/** The camera of the player: in the shadow map, `cameraPosition` is the one of the sun. */
const eye = uniform(new THREE.Vector2());

type Tile = { center: THREE.Vector3; levels: THREE.InstancedMesh[] };

export class Forest {
  readonly group = new THREE.Group();
  private readonly tiles: Tile[];

  constructor(track: Track, assets: Assets, renderer: THREE.WebGPURenderer) {
    const branches = firMaterial(assets.firTwigs, "near");
    const levels = [firGeometry(20, 7), firGeometry(14, 6)];
    this.tiles = groupByTile(track).map((ids) => {
      const meshes = levels.map((geometry) => plant(track.trees, ids, geometry, branches));
      this.group.add(...meshes);
      return { center: meshes[0].boundingSphere!.center, levels: meshes };
    });
    // all the pictures in one draw call: the shader hides the ones that are close
    const all = Array.from({ length: track.treeCount }, (_, id) => id);
    const pictures = firMaterial(photographFir(renderer, assets), "far");
    this.group.add(plant(track.trees, all, impostorGeometry(), pictures));
  }

  /** Choose the detail of each tile for this camera. */
  update(camera: THREE.Vector3) {
    eye.value.set(camera.x, camera.z);
    for (const { center, levels } of this.tiles) {
      const distance = center.distanceTo(camera);
      const level = distance < DETAILED ? 0 : 1;
      const visible = distance < PICTURES + TILE;
      levels.forEach((mesh, i) => (mesh.visible = visible && i === level));
      levels[level].castShadow = distance < SHADOWS;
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
  const mesh = new THREE.InstancedMesh(geometry.clone(), material, ids.length);
  const place = new THREE.Object3D();
  const places = new Float32Array(ids.length * 3);
  ids.forEach((id, slot) => {
    const [x, y, z, scale] = trees.subarray(id * 4, id * 4 + 4);
    places.set([x, y, z], slot * 3);
    place.position.set(x, y, z);
    place.rotation.y = id; // any angle: no two neighbours look the same
    place.scale.set(scale * 0.9, scale, scale * 0.9);
    place.updateMatrix();
    mesh.setMatrixAt(slot, place.matrix);
  });
  mesh.geometry.setAttribute("place", new THREE.InstancedBufferAttribute(places, 3));
  mesh.computeBoundingSphere();
  mesh.receiveShadow = true;
  mesh.renderOrder = 1; // after the houses and the ground, which hide many of them
  return mesh;
}

function firMaterial(picture: THREE.Texture, range: "near" | "far") {
  const material = new THREE.MeshLambertNodeMaterial({ side: THREE.DoubleSide, alphaTest: 0.3 });
  const twig = texture(picture, uv());
  // a flat picture has no shade between its branches: darker, above all at the bottom
  const depth =
    range === "near" ? vec3(1) : vec3(0.42, 0.56, 0.36).mul(uv().y.oneMinus().add(0.55));
  const albedo = twig.rgb.mul(mix(0.75, 1.35, hash(instanceIndex))).mul(depth);
  material.colorNode = albedo;
  material.emissiveNode = skyLight(albedo, normalLocal.y);
  // needles thinner than a pixel average out to nothing far away: thicken them
  const thicker = range === "near" ? positionView.z.negate().div(45).add(1).min(4) : float(1.4);
  material.opacityNode = twig.a.mul(thicker);
  // the back of a branch is lit like its front
  material.normalNode = transformNormalToView(normalLocal);
  // a tree is either a model or a picture: the other one shrinks to nothing
  const place = attribute<"vec3">("place", "vec3");
  const far = step(PICTURES, place.xz.sub(eye).length());
  const shown = range === "near" ? far.oneMinus() : far;
  material.positionNode = mix(place, positionLocal, shown);
  return material;
}
