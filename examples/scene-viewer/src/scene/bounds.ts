import * as THREE from "three/webgpu";
import { elementOf } from "./elementStates";

/** The box around some elements only. */
export function boxOf(model: THREE.Object3D, elements: Set<number>) {
  const box = new THREE.Box3();
  const point = new THREE.Vector3();
  model.updateMatrixWorld(true);
  model.traverse((o) => {
    if (!(o instanceof THREE.Mesh)) return;
    const { position } = o.geometry.attributes;
    for (let i = 0; i < position.count; i++)
      if (elements.has(elementOf(o, i)!))
        box.expandByPoint(point.fromBufferAttribute(position, i).applyMatrix4(o.matrixWorld));
  });
  return box;
}
