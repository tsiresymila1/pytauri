// A small boxy hatchback made of slabs and boxes, front towards +Z.
import * as THREE from "three/webgpu";

export type CarModel = {
  group: THREE.Group;
  body: THREE.Group;
  wheels: THREE.Object3D[]; // front ones first; each steers, its first child rolls
  brake: THREE.MeshStandardNodeMaterial;
};

type Paints = ReturnType<typeof paints>;
type Size = [width: number, height: number, depth: number];
type Position = [x: number, y: number, z: number];

/** `ghost`: the translucent rival. */
export function buildCar(ghost = false): CarModel {
  const colors = paints(ghost);
  const body = buildBody(colors);
  const wheels = [
    [0.8, 1.25],
    [-0.8, 1.25],
    [0.8, -1.38],
    [-0.8, -1.38],
  ].map(([x, z]) => buildWheel(colors, x, z));
  const group = new THREE.Group();
  group.add(body, ...wheels);
  if (!ghost) group.traverse((o) => (o.castShadow = true));
  return { group, body, wheels, brake: colors.brake };
}

function paints(ghost: boolean) {
  const make = (color: number, roughness: number, metalness = 0) => {
    const look = { roughness, metalness, flatShading: true };
    return new THREE.MeshStandardNodeMaterial(
      ghost
        ? { ...look, color: 0x9fe0d8, transparent: true, opacity: 0.32, depthWrite: false }
        : { ...look, color },
    );
  };
  return {
    paint: make(0xd9672b, 0.35, 0.1),
    glass: make(0x25323a, 0.15, 0.3),
    dark: make(0x1d1d20, 0.8),
    lamp: make(0xfff0c8, 0.3),
    brake: make(0x5a1210, 0.4),
    hub: make(0xcfc8ba, 0.4),
  };
}

function buildBody({ paint, glass, dark, lamp, brake }: Paints) {
  const body = new THREE.Group();
  body.add(
    slab(
      [
        [-1.92, 0.46],
        [-1.0, 0.3],
        [1.1, 0.3],
        [1.95, 0.4],
        [2.0, 0.66],
        [0.95, 0.9],
        [-1.85, 0.98],
        [-2.0, 0.7],
      ],
      1.74,
      paint,
    ),
    slab(
      [
        [0.9, 0.88],
        [0.15, 1.38],
        [-1.35, 1.4],
        [-1.86, 0.95],
      ],
      1.46,
      glass,
    ),
    slab(
      [
        [0.2, 1.36],
        [0.1, 1.43],
        [-1.5, 1.45],
        [-1.45, 1.38],
      ],
      1.5,
      paint,
    ),
    box([1.78, 0.14, 1.9], [0, 0.32, 0], dark),
    box([1.4, 0.05, 0.34], [0, 1.43, -1.6], dark),
  );
  for (const side of [0.6, -0.6]) {
    body.add(
      box([0.34, 0.14, 0.06], [side, 0.62, 1.99], lamp),
      box([0.42, 0.13, 0.06], [side, 0.78, -1.97], brake),
    );
  }
  return body;
}

function buildWheel({ dark, hub }: Paints, x: number, z: number) {
  const tyre = new THREE.CylinderGeometry(0.33, 0.33, 0.24, 14).rotateZ(Math.PI / 2);
  const rolling = new THREE.Group();
  rolling.add(new THREE.Mesh(tyre, dark), box([0.26, 0.34, 0.1], [0, 0, 0], hub));
  const steering = new THREE.Group();
  steering.add(rolling);
  steering.position.set(x, 0.33, z);
  return steering;
}

/** A side profile of [z, y] points, extruded across the car. */
function slab(profile: [number, number][], width: number, material: THREE.Material) {
  const shape = new THREE.Shape(profile.map(([z, y]) => new THREE.Vector2(z, y)));
  const geometry = new THREE.ExtrudeGeometry(shape, { depth: width, bevelEnabled: false });
  geometry.translate(0, 0, -width / 2).rotateY(-Math.PI / 2);
  return new THREE.Mesh(geometry, material);
}

function box(size: Size, position: Position, material: THREE.Material) {
  const mesh = new THREE.Mesh(new THREE.BoxGeometry(...size), material);
  mesh.position.set(...position);
  return mesh;
}
