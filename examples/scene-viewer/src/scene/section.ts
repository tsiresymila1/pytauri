// The cuts: what is beyond a height, or beyond a vertical plane, is not drawn.
import * as THREE from "three/webgpu";
import { float, positionWorld, uniform } from "three/tsl";

export const AXES = ["height", "eastWest", "northSouth"] as const;
export type Axis = (typeof AXES)[number];

const COMPONENT = { height: "y", eastWest: "x", northSouth: "z" } as const;
const FAR = 1e6;

export class Section {
  private readonly limits = uniform(new THREE.Vector3(FAR, FAR, FAR));

  /** Something is cut, or nothing any more. */
  onChange = (_cutting: boolean) => {};

  /** Keep what is under `limit`, in metres; `null`: everything. */
  set(axis: Axis, limit: number | null) {
    this.limits.value[COMPONENT[axis]] = limit ?? FAR;
    this.tell();
  }

  clear() {
    this.limits.value.setScalar(FAR);
    this.tell();
  }

  private tell() {
    const { x, y, z } = this.limits.value;
    this.onChange(Math.min(x, y, z) < FAR);
  }

  keeps({ x, y, z }: THREE.Vector3) {
    const { value } = this.limits;
    return x <= value.x && y <= value.y && z <= value.z;
  }

  /** For the shaders: is this point drawn? */
  readonly kept = positionWorld.lessThanEqual(this.limits).all();
  /** For the shaders: is anything cut? */
  readonly cutting = this.limits.lessThan(float(FAR)).any();
}
