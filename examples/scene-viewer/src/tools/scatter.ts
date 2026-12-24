// Plants are never twice the same: turned and sized by chance.
import * as THREE from "three/webgpu";

const VARIED = ["tree", "wide-tree", "plant:grass", "plant:flowers"];

export const varied = (kind: string) => VARIED.includes(kind);

export function someWay() {
  const size = 0.8 + Math.random() * 0.45;
  return { turn: Math.random() * 2 * Math.PI, size: new THREE.Vector3(size, size, size) };
}
