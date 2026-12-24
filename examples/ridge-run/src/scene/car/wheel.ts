// A wheel: tyre, rim with ten spokes, brake disc. Its axle is along x.
import * as THREE from "three/webgpu";
import { mergeGeometries } from "three/addons/utils/BufferGeometryUtils.js";

export const WHEEL_RADIUS = 0.33;

const rubber = new THREE.MeshStandardNodeMaterial({ color: 0x0b0b0c, roughness: 0.92 });
const alloy = new THREE.MeshStandardNodeMaterial({
  color: 0x8d9196,
  roughness: 0.32,
  metalness: 0.95,
});
const iron = new THREE.MeshStandardNodeMaterial({
  color: 0x2c2c2e,
  roughness: 0.6,
  metalness: 0.6,
});
const shapes = {
  tyre: tyre(),
  rim: rim(),
  disc: turned([
    [0, -0.02],
    [0.17, -0.02],
    [0.17, 0.02],
    [0, 0.02],
  ]),
};

/** `side`: 1 for the left of the car, -1 for the right. */
export function buildWheel(side: number) {
  const wheel = new THREE.Group();
  wheel.add(
    new THREE.Mesh(shapes.tyre, rubber),
    new THREE.Mesh(shapes.rim, alloy),
    new THREE.Mesh(shapes.disc, iron),
  );
  wheel.scale.x = side; // the spokes look outwards
  return wheel;
}

/** A [radius, x] outline turned around the axle. */
function turned(outline: [number, number][], segments = 40) {
  return new THREE.LatheGeometry(
    outline.map(([r, x]) => new THREE.Vector2(r, x)),
    segments,
  ).rotateZ(-Math.PI / 2);
}

function tyre() {
  const r = WHEEL_RADIUS;
  return turned([
    [0.225, -0.1],
    [r - 0.03, -0.112],
    [r - 0.006, -0.095],
    [r, -0.06],
    [r, 0.06],
    [r - 0.006, 0.095],
    [r - 0.03, 0.112],
    [0.225, 0.1],
  ]);
}

function rim() {
  const barrel = turned([
    [0.2, -0.09],
    [0.21, 0.06],
    [0.232, 0.1],
    [0.224, 0.106],
    [0.205, 0.07],
  ]);
  const hub = new THREE.CylinderGeometry(0.045, 0.055, 0.05, 20)
    .rotateZ(-Math.PI / 2)
    .translate(0.07, 0, 0);
  const spokes = Array.from({ length: 10 }, (_, i) =>
    new THREE.BoxGeometry(0.022, 0.18, 0.024)
      .translate(0.08, 0.125, i % 2 ? 0.022 : -0.022)
      .rotateX(Math.floor(i / 2) * ((Math.PI * 2) / 5)),
  );
  return mergeGeometries([barrel, hub, ...spokes])!;
}
