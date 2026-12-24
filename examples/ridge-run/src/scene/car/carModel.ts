// The car of tools/car, put on its four wheels.
import * as THREE from "three/webgpu";
import { Driver } from "./driver";

// same as RADIUS and AXLES in tools/car
export const WHEEL_RADIUS = 0.33;
const LOWERED = 0.035; // metres: the body sits close to its wheels
const AXLES = [
  { z: 1.32, track: 0.8, width: 1 }, // `track`: from the middle of the car to a wheel
  { z: -1.32, track: 0.82, width: 1.18 },
];

export type CarModel = {
  group: THREE.Group;
  body: THREE.Object3D;
  wheels: THREE.Group[]; // front ones first; each steers, its "wheel" rolls
  driver: Driver;
  /** The rectangles that the game draws: dials, screen, mirrors. */
  live: (name: string) => THREE.Mesh;
  brake: (force: number) => void; // 0 to 1
};

export function buildCar(model: THREE.Group): CarModel {
  const body = part(model, "body");
  const driver = new Driver(body);
  body.position.y = -LOWERED;
  const wheels = AXLES.flatMap(({ z, track, width }) =>
    [1, -1].map((side) => mountWheel(model, side * track, z, width)),
  );
  const group = new THREE.Group();
  group.add(body, ...wheels);
  group.traverse((o) => (o.receiveShadow = true));

  const lamps = material(body, "taillight");
  const glow = lamps.emissiveIntensity;
  return {
    group,
    body,
    wheels,
    driver,
    live: (name) => body.getObjectByName(name) as THREE.Mesh,
    brake: (force) => (lamps.emissiveIntensity = glow * (1 + force * 4)),
  };
}

/** The translucent rival: only its paint and its glass. */
export function buildGhost(model: THREE.Group): THREE.Group {
  const light = new THREE.MeshStandardNodeMaterial({
    color: 0xbfe6ff,
    transparent: true,
    opacity: 0.28,
    depthWrite: false,
    roughness: 0.3,
  });
  const ghost = new THREE.Group();
  for (const name of ["merged", "glass"])
    ghost.add(new THREE.Mesh(mesh(model, name).geometry, light));
  return ghost;
}

function mountWheel(model: THREE.Group, x: number, z: number, width: number) {
  const mount = new THREE.Group();
  mount.add(part(model, "wheel"), part(model, "caliper"));
  mount.scale.x = Math.sign(x) * width; // the face looks outwards
  mount.position.set(x, WHEEL_RADIUS, z);
  return mount;
}

const part = (model: THREE.Group, name: string) => model.getObjectByName(name)!.clone();
const mesh = (from: THREE.Object3D, name: string) =>
  from.getObjectByName(`body-${name}`) as THREE.Mesh;
const material = (from: THREE.Object3D, name: string) =>
  mesh(from, name).material as THREE.MeshStandardMaterial;
