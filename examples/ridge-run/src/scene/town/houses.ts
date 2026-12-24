// The houses of services/town.py: one box and one roof, instanced.
import * as THREE from "three/webgpu";
import { attribute, normalLocal, positionGeometry, smoothstep, texture, vec2 } from "three/tsl";
import type { Town } from "../../sim/track";
import type { Assets } from "../assets";
import { houseMaterial } from "./houseMaterial";

export const BASEMENT = 4; // metres under the pavement, for the houses on a slope
const EAVES = 0.55; // how far the roof goes past the walls
const PITCH = 0.36; // height of the roof for one metre of depth

export function buildHouses({ houses, houseCount }: Town, assets: Assets) {
  const walls = instances(
    new THREE.BoxGeometry(1, 1, 1).translate(0, 0.5, 0),
    houseMaterial(assets),
    houseCount,
  );
  const roofs = instances(roofGeometry(), roofMaterial(assets), houseCount);
  const sizes = new Float32Array(houseCount * 4);
  const place = new THREE.Object3D();
  for (let i = 0; i < houseCount; i++) {
    const [x, y, z, yaw, width, height, depth, tint] = houses.subarray(i * 8, i * 8 + 8);
    sizes.set([width, height, depth, tint], i * 4);
    place.rotation.y = yaw;
    place.position.set(x, y - BASEMENT, z);
    place.scale.set(width, height + BASEMENT, depth);
    place.updateMatrix();
    walls.setMatrixAt(i, place.matrix);
    place.position.y = y + height;
    place.scale.set(width + 0.3, depth * PITCH, depth + EAVES * 2);
    place.updateMatrix();
    roofs.setMatrixAt(i, place.matrix);
  }
  for (const mesh of [walls, roofs]) {
    mesh.geometry.setAttribute("size", new THREE.InstancedBufferAttribute(sizes, 4));
    mesh.computeBoundingSphere();
  }
  return [walls, roofs];
}

function instances(geometry: THREE.BufferGeometry, material: THREE.Material, count: number) {
  const mesh = new THREE.InstancedMesh(geometry, material, count);
  mesh.castShadow = mesh.receiveShadow = true;
  return mesh;
}

/** A ridge along x, with a thin edge. */
function roofGeometry() {
  const shape = new THREE.Shape();
  for (const [z, y] of [
    [-0.5, -0.06],
    [-0.5, 0],
    [0, 1],
    [0.5, 0],
    [0.5, -0.06],
  ])
    shape.lineTo(z, y);
  return new THREE.ExtrudeGeometry(shape, { depth: 1, bevelEnabled: false })
    .translate(0, 0, -0.5)
    .rotateY(Math.PI / 2);
}

function roofMaterial({ tiles }: Assets) {
  const size = attribute<"vec4">("size", "vec4");
  const along = positionGeometry.x.mul(size.x);
  const down = positionGeometry.z.abs().mul(size.z).mul(1.06);
  const top = smoothstep(0.1, 0.3, normalLocal.y);
  const material = new THREE.MeshStandardNodeMaterial({ roughness: 0.85 });
  const photo = texture(tiles.color, vec2(along, down).div(3.2)).rgb;
  const old = size.w.mul(0.5).add(0.5);
  material.colorNode = photo.mul(top.mul(0.45).add(0.35)).mul(old);
  return material;
}
