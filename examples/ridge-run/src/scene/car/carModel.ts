// The car, front towards +Z, put together from its body, its wheels and a few parts.
import * as THREE from "three/webgpu";
import { cabinGeometry, hullGeometry } from "./bodyGeometry";
import { AXLES, cabinMaterial, hullMaterial } from "./bodyMaterials";
import { buildWheel, WHEEL_RADIUS } from "./wheel";

const TRACK = 0.79; // half distance between the wheels

export type CarModel = {
  group: THREE.Group;
  body: THREE.Group;
  wheels: THREE.Group[]; // front ones first; each steers, its first child rolls
  brake: { value: number };
};

export function buildCar(): CarModel {
  const hull = hullMaterial();
  const body = new THREE.Group();
  body.add(
    new THREE.Mesh(hullGeometry(), hull.material),
    new THREE.Mesh(cabinGeometry(), cabinMaterial()),
    ...parts(),
  );
  const wheels = AXLES.flatMap((z) => [1, -1].map((side) => mountWheel(side, z)));
  const group = new THREE.Group();
  group.add(body, ...wheels);
  group.traverse((o) => (o.castShadow = o.receiveShadow = true));
  return { group, body, wheels, brake: hull.brake };
}

/** The translucent rival: only its shape. */
export function buildGhost(): THREE.Group {
  const material = new THREE.MeshStandardNodeMaterial({
    color: 0xbfe6ff,
    transparent: true,
    opacity: 0.28,
    depthWrite: false,
    roughness: 0.3,
  });
  const group = new THREE.Group();
  group.add(new THREE.Mesh(hullGeometry(), material), new THREE.Mesh(cabinGeometry(), material));
  return group;
}

function mountWheel(side: number, z: number) {
  const mount = new THREE.Group();
  mount.add(buildWheel(side));
  mount.position.set(side * TRACK, WHEEL_RADIUS, z);
  return mount;
}

function parts() {
  const black = new THREE.MeshStandardNodeMaterial({ color: 0x060607, roughness: 0.7 });
  const steel = new THREE.MeshStandardNodeMaterial({
    color: 0x9a9a9a,
    roughness: 0.25,
    metalness: 1,
  });
  const plate = new THREE.MeshStandardNodeMaterial({ color: 0xd8d8d2, roughness: 0.5 });
  const box = (w: number, h: number, d: number) => new THREE.BoxGeometry(w, h, d);
  const pipe = new THREE.CylinderGeometry(0.035, 0.035, 0.14, 16, 1, true).rotateX(Math.PI / 2);
  const mirror = new THREE.SphereGeometry(0.1, 20, 12).scale(1.1, 0.7, 0.6);
  const at = (g: THREE.BufferGeometry, m: THREE.Material, x: number, y: number, z: number) => {
    const mesh = new THREE.Mesh(g, m);
    mesh.position.set(x, y, z);
    return mesh;
  };
  return [
    at(box(1.08, 0.34, 3.5), black, 0, 0.45, 0), // seen through the wheel arches
    at(box(0.5, 0.11, 0.02), plate, 0, 0.6, -2.075),

    at(pipe, steel, 0.5, 0.33, -2.03),
    at(pipe, steel, -0.5, 0.33, -2.03),
    at(mirror, black, 0.83, 0.97, 0.42),
    at(mirror, black, -0.83, 0.97, 0.42),
  ];
}
