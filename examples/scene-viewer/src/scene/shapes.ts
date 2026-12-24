// Objects that are not in a file: simple shapes, to draw a wall or a pool, and lamps.
import * as THREE from "three/webgpu";
import { colorOf } from "./lamps";

/** "shape:box", or "shape:box:brick" with a finish. */
export const SHAPE = "shape:";
/** "lamp:bulb", "lamp:spot". */
export const LAMP = "lamp:";

/** "element:" and a GUID: a copy of an element of the building. */
export const ELEMENT = "element:";

export const SHAPES: Record<string, string> = {
  "shape:box": "Box",
  "shape:cylinder": "Cylinder",
  "shape:prism": "Prism",
};
export const LAMPS: Record<string, string> = { "lamp:bulb": "Bulb", "lamp:spot": "Spot" };

export const isShape = (kind: string) => kind.startsWith(SHAPE);
export const isLamp = (kind: string) => kind.startsWith(LAMP);
export const shapeOf = (kind: string) => kind.split(":").slice(0, 2).join(":");
export const finishIdOf = (kind: string) => kind.split(":")[2] ?? "plaster";
export const withFinish = (kind: string, finish: string) => `${shapeOf(kind)}:${finish}`;

const GEOMETRIES: Record<string, () => THREE.BufferGeometry> = {
  "shape:box": () => new THREE.BoxGeometry(1, 1, 1),
  "shape:cylinder": () => new THREE.CylinderGeometry(0.5, 0.5, 1, 48),
  // a roof: half a box
  "shape:prism": () => {
    const side = new THREE.Shape([
      new THREE.Vector2(-0.5, -0.5),
      new THREE.Vector2(0.5, -0.5),
      new THREE.Vector2(0, 0.5),
    ]);
    return new THREE.ExtrudeGeometry(side, { depth: 1, bevelEnabled: false }).translate(0, 0, -0.5);
  },
};

/** One metre on each side, standing on the ground. */
export const shapeGeometry = (kind: string) => GEOMETRIES[shapeOf(kind)]().translate(0, 0.5, 0);

/** What is seen of a lamp: it hangs under its point. */
export function lampMeshes(kind: string): THREE.Mesh[] {
  const glow = new THREE.MeshBasicMaterial({ color: colorOf(3000).multiplyScalar(3) });
  const metal = new THREE.MeshStandardMaterial({ color: 0x2a2d30, roughness: 0.5 });
  if (kind === "lamp:spot")
    return [
      new THREE.Mesh(new THREE.CylinderGeometry(0.05, 0.05, 0.09, 24), metal),
      new THREE.Mesh(new THREE.CylinderGeometry(0.04, 0.04, 0.01, 24).translate(0, -0.05, 0), glow),
    ];
  return [new THREE.Mesh(new THREE.SphereGeometry(0.07, 24, 16), glow)];
}
