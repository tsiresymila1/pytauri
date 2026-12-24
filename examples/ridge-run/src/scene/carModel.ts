// The car of tools/car, put on its four wheels.
import * as THREE from "three/webgpu";
import { Driver } from "./driver";
import { positionLocal, smoothstep, vec2 } from "three/tsl";

// same as RADIUS and AXLES in tools/car
export const WHEEL_RADIUS = 0.33;
const AXLES = [
  { z: 1.32, track: 0.8 }, // from the middle of the car to a wheel
  { z: -1.32, track: 0.83 },
];

export type CarModel = {
  group: THREE.Group;
  body: THREE.Object3D;
  wheels: THREE.Group[]; // front ones first; each steers, its "wheel" rolls
  driver: Driver;
  brake: (force: number) => void; // 0 to 1
};

export function buildCar(model: THREE.Group): CarModel {
  const body = part(model, "body");
  const driver = new Driver(body);
  const wheels = AXLES.flatMap(({ z, track }) =>
    [1, -1].map((side) => mountWheel(model, side * track, z)),
  );
  const group = new THREE.Group();
  group.add(body, ...wheels);
  group.traverse((o) => (o.receiveShadow = true));
  group.add(shadeUnder(), shadowCaster(model));

  const lamps = material(body, "taillight");
  const glow = lamps.emissiveIntensity;
  return {
    group,
    body,
    wheels,
    driver,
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

function mountWheel(model: THREE.Group, x: number, z: number) {
  const mount = new THREE.Group();
  mount.add(part(model, "wheel"), part(model, "caliper"));
  mount.scale.x = Math.sign(x); // the face looks outwards
  mount.position.set(x, WHEEL_RADIUS, z);
  return mount;
}

/** A simple outline of the car, only there to be seen by the sun. */
function shadowCaster(model: THREE.Group) {
  const outline = model.getObjectByName("shadow")!.children[0] as THREE.Mesh;
  const unseen = new THREE.MeshBasicNodeMaterial({ colorWrite: false, depthWrite: false });
  const caster = new THREE.Mesh(outline.geometry, unseen);
  caster.castShadow = true;
  return caster;
}

/** The road just under the car gets no light from the sky. */
function shadeUnder() {
  const shade = new THREE.MeshBasicNodeMaterial({
    color: 0x000000,
    transparent: true,
    depthWrite: false,
  });
  const edge = positionLocal.xz.abs().sub(vec2(0.72, 1.85)).max(0).length();
  shade.opacityNode = smoothstep(0.5, 0, edge).mul(0.42);
  const plane = new THREE.Mesh(new THREE.PlaneGeometry(2.6, 5).rotateX(-Math.PI / 2), shade);
  plane.position.y = 0.015;
  return plane;
}

const part = (model: THREE.Group, name: string) => model.getObjectByName(name)!.clone();
const mesh = (from: THREE.Object3D, name: string) =>
  from.getObjectByName(`body-${name}`) as THREE.Mesh;
const material = (from: THREE.Object3D, name: string) =>
  mesh(from, name).material as THREE.MeshStandardMaterial;
