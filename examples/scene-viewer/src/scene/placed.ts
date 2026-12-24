// An object put in or around the building.
import * as THREE from "three/webgpu";

export type Placed = {
  kind: string;
  position: THREE.Vector3;
  turn: number;
  size: THREE.Vector3;
  /** Of a lamp: see `Lamp`. */
  power: number;
  warmth: number;
  /** Where it goes, for what moves. */
  way: THREE.Vector3[];
};

const UP = new THREE.Vector3(0, 1, 0);

/** With the usual values for what is not said. */
export const placed = (kind: string, given: Partial<Omit<Placed, "kind">> = {}): Placed => ({
  kind,
  position: new THREE.Vector3(),
  turn: 0,
  size: new THREE.Vector3(1, 1, 1),
  power: 1,
  warmth: 3000,
  way: [],
  ...given,
});

export const matrixOf = ({ position, turn, size }: Pick<Placed, "position" | "turn" | "size">) =>
  new THREE.Matrix4().compose(position, new THREE.Quaternion().setFromAxisAngle(UP, turn), size);
