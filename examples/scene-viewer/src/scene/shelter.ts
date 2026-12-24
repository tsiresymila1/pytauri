// What is under a roof: the height of the highest thing over each point of the ground, seen
// from above. Rain and snow stop there, and less light of the sky comes in below.
import * as THREE from "three/webgpu";
import { float, ivec2, positionWorld, smoothstep, textureLoad, uniform, vec2 } from "three/tsl";
import { elementOf } from "./elementStates";
import type { ElementStates } from "./elementStates";

const SIDE = 384; // points along each side
const MARGIN = 2; // metres around the building
const NOTHING = -1e4;
const DEEP = 3; // metres from the edge of the roof to where it is dark
const INSIDE = 0.34; // the light of the sky that reaches the middle of a room

export class Shelter {
  /** Red: the height; green: how much of the sky is seen from under it. */
  private readonly data = new Float32Array(SIDE * SIDE * 4);
  private readonly map = new THREE.DataTexture(
    this.data,
    SIDE,
    SIDE,
    THREE.RGBAFormat,
    THREE.FloatType,
  );
  private readonly corner = uniform(new THREE.Vector2());
  private readonly size = uniform(new THREE.Vector2(1, 1));

  constructor() {
    this.clear();
  }

  /** Look at the building from above again: something was hidden, or moved. */
  update(model: THREE.Object3D, box: THREE.Box3, states: ElementStates | null) {
    this.corner.value.set(box.min.x - MARGIN, box.min.z - MARGIN);
    this.size.value.set(box.max.x - box.min.x, box.max.z - box.min.z).addScalar(2 * MARGIN);
    this.clear();
    model.updateMatrixWorld(true);
    model.traverse((o) => {
      if (!(o instanceof THREE.Mesh) || !o.visible || o.material.transparent) return;
      const { position } = o.geometry.attributes;
      const { index } = o.geometry;
      const count = index ? index.count : position.count;
      const corners = [0, 1, 2].map(() => new THREE.Vector3());
      for (let i = 0; i < count; i += 3) {
        const first = index ? index.getX(i) : i;
        const element = states && elementOf(o, first);
        if (element != null && !states!.isShown(element)) continue;
        corners.forEach((corner, k) =>
          corner
            .fromBufferAttribute(position, index ? index.getX(i + k) : i + k)
            .applyMatrix4(o.matrixWorld),
        );
        this.draw(corners);
      }
    });
    this.spread();
    this.map.needsUpdate = true;
  }

  /** For the shaders: 1 where rain falls on this point, 0 under a roof. */
  readonly open = (point: THREE.Node<"vec3"> = positionWorld) => {
    const { inside, height } = this.look(point);
    return smoothstep(-0.25, -0.05, point.y.sub(height)).mul(inside).add(inside.oneMinus()).min(1);
  };

  /** For the shaders: how much of the light of the sky comes to this point. */
  readonly sky = () => {
    const { inside, height, seen } = this.look(positionWorld);
    const under = smoothstep(-0.15, -0.6, positionWorld.y.sub(height)).mul(inside);
    return float(1).sub(under.mul(seen.oneMinus()).mul(1 - INSIDE));
  };

  private look(point: THREE.Node<"vec3">) {
    const place = vec2(point.x, point.z).sub(this.corner).div(this.size);
    const within = place.greaterThan(0).all().and(place.lessThan(1).all());
    const texel = textureLoad(this.map, ivec2(place.clamp(0, 0.9999).mul(SIDE)));
    return { inside: within.select(float(1), 0), height: texel.r, seen: texel.g };
  }

  private clear() {
    for (let i = 0; i < this.data.length; i += 4) this.data.set([NOTHING, 1, 0, 0], i);
    this.map.needsUpdate = true;
  }

  /** A triangle, on the grid. */
  private draw([a, b, c]: THREE.Vector3[]) {
    const [x, z] = [this.corner.value.x, this.corner.value.y];
    const [sx, sz] = [SIDE / this.size.value.x, SIDE / this.size.value.y];
    const [ax, az, bx, bz, cx, cz] = [a, b, c].flatMap((p) => [(p.x - x) * sx, (p.z - z) * sz]);
    const area = (bx - ax) * (cz - az) - (bz - az) * (cx - ax);
    if (Math.abs(area) < 1e-6) return; // a wall: it covers nothing
    const low = (...v: number[]) => Math.max(0, Math.floor(Math.min(...v)));
    const high = (...v: number[]) => Math.min(SIDE - 1, Math.ceil(Math.max(...v)));
    for (let j = low(az, bz, cz); j <= high(az, bz, cz); j++)
      for (let i = low(ax, bx, cx); i <= high(ax, bx, cx); i++) {
        const [px, pz] = [i + 0.5, j + 0.5];
        const u = ((bx - px) * (cz - pz) - (bz - pz) * (cx - px)) / area;
        const v = ((cx - px) * (az - pz) - (cz - pz) * (ax - px)) / area;
        if (u < -0.001 || v < -0.001 || u + v > 1.001) continue;
        const height = u * a.y + v * b.y + (1 - u - v) * c.y;
        const at = (j * SIDE + i) * 4;
        if (height > this.data[at]) this.data[at] = height;
      }
  }

  /** From the edge of a roof to its middle, less and less sky. */
  private spread() {
    const far = this.distances();
    const deep = (DEEP * SIDE) / Math.max(this.size.value.x, this.size.value.y);
    for (let i = 0; i < far.length; i++) this.data[i * 4 + 1] = Math.max(0, 1 - far[i] / deep);
  }

  /** How many points to the nearest one without a roof: two passes over the grid. */
  private distances() {
    const far = new Float32Array(SIDE * SIDE);
    const near = (i: number, j: number) =>
      i < 0 || j < 0 || i >= SIDE || j >= SIDE ? 0 : far[j * SIDE + i];
    const pass = (i: number, j: number, way: number) => {
      const at = j * SIDE + i;
      const beside = Math.min(near(i - way, j), near(i, j - way)) + 1;
      far[at] = this.data[at * 4] === NOTHING ? 0 : Math.min(far[at], beside);
    };
    far.fill(1e6);
    for (let j = 0; j < SIDE; j++) for (let i = 0; i < SIDE; i++) pass(i, j, 1);
    for (let j = SIDE - 1; j >= 0; j--) for (let i = SIDE - 1; i >= 0; i--) pass(i, j, -1);
    return far;
  }
}
