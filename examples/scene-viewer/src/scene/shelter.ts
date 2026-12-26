// What is under a roof: the height of the highest thing over each point of the ground, seen
// from above. Rain and snow stop there, and less light of the sky comes in below.
import * as THREE from "three/webgpu";
import {
  float,
  ivec2,
  normalWorldGeometry,
  positionWorld,
  smoothstep,
  textureLoad,
  uniform,
  vec2,
} from "three/tsl";
import type { Triangles } from "./triangles";

const SIDE = 384; // points along each side
const MARGIN = 2; // metres around the building
const NOTHING = -1e4;
const DEEP = 3; // metres from the edge of the roof to where it is dark
const LAND = 1; // metres over the ground: what is lower is no roof, the land may be a slab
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
  update(triangles: Triangles, box: THREE.Box3, ground: number) {
    this.corner.value.set(box.min.x - MARGIN, box.min.z - MARGIN);
    this.size.value.set(box.max.x - box.min.x, box.max.z - box.min.z).addScalar(2 * MARGIN);
    this.clear();
    triangles.each((a, b, c) => this.draw(a, b, c));
    this.spread(ground + LAND);
    this.map.needsUpdate = true;
  }

  /** For the shaders: 1 where rain falls on this point, 0 under a roof. */
  readonly open = (point: THREE.Node<"vec3"> = positionWorld) => {
    const { inside, height } = this.look(point);
    return smoothstep(-0.25, -0.05, point.y.sub(height)).mul(inside).add(inside.oneMinus()).min(1);
  };

  /** For the shaders: how much of the light of the sky comes to this point. */
  readonly sky = () => {
    // in front of the face: a wall is not under its own top
    const before = this.size.x.max(this.size.y).mul(1.5 / SIDE);
    const { inside, height, seen } = this.look(positionWorld.add(normalWorldGeometry.mul(before)));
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

  /** A triangle, on the grid, row by row. */
  private draw(a: THREE.Vector3, b: THREE.Vector3, c: THREE.Vector3) {
    const [x, z] = [this.corner.value.x, this.corner.value.y];
    const [sx, sz] = [SIDE / this.size.value.x, SIDE / this.size.value.y];
    const [ax, bx, cx] = [(a.x - x) * sx, (b.x - x) * sx, (c.x - x) * sx];
    const [az, bz, cz] = [(a.z - z) * sz, (b.z - z) * sz, (c.z - z) * sz];
    const area = (bx - ax) * (cz - az) - (bz - az) * (cx - ax);
    if (Math.abs(area) < 1e-6) return; // a wall: it covers nothing
    // the height is a plane over the grid
    const alongX = ((b.y - a.y) * (cz - az) - (c.y - a.y) * (bz - az)) / area;
    const alongZ = ((c.y - a.y) * (bx - ax) - (b.y - a.y) * (cx - ax)) / area;
    const first = Math.max(0, Math.ceil(Math.min(az, bz, cz) - 0.5));
    const last = Math.min(SIDE - 1, Math.floor(Math.max(az, bz, cz) - 0.5));
    for (let j = first; j <= last; j++) {
      let [low, high] = [Infinity, -Infinity];
      const cross = (px: number, pz: number, qx: number, qz: number) => {
        const t = (j + 0.5 - pz) / (qz - pz);
        if (!(t >= 0 && t <= 1)) return;
        const at = px + (qx - px) * t;
        low = Math.min(low, at);
        high = Math.max(high, at);
      };
      cross(ax, az, bx, bz);
      cross(bx, bz, cx, cz);
      cross(cx, cz, ax, az);
      const from = Math.max(0, Math.ceil(low - 0.5));
      const to = Math.min(SIDE - 1, Math.floor(high - 0.5));
      for (let i = from; i <= to; i++) {
        const height = a.y + (i + 0.5 - ax) * alongX + (j + 0.5 - az) * alongZ;
        const at = (j * SIDE + i) * 4;
        if (height > this.data[at]) this.data[at] = height;
      }
    }
  }

  /** From the edge of a roof to its middle, less and less sky. */
  private spread(lowest: number) {
    const far = this.distances(lowest);
    const deep = (DEEP * SIDE) / Math.max(this.size.value.x, this.size.value.y);
    for (let i = 0; i < far.length; i++) this.data[i * 4 + 1] = Math.max(0, 1 - far[i] / deep);
  }

  /** How many points to the nearest one without a roof: two passes over the grid. */
  private distances(lowest: number) {
    const far = new Float32Array(SIDE * SIDE);
    const near = (i: number, j: number) =>
      i < 0 || j < 0 || i >= SIDE || j >= SIDE ? 0 : far[j * SIDE + i];
    const pass = (i: number, j: number, way: number) => {
      const at = j * SIDE + i;
      const beside = Math.min(near(i - way, j), near(i, j - way)) + 1;
      far[at] = this.data[at * 4] < lowest ? 0 : Math.min(far[at], beside);
    };
    far.fill(1e6);
    for (let j = 0; j < SIDE; j++) for (let i = 0; i < SIDE; i++) pass(i, j, 1);
    for (let j = SIDE - 1; j >= 0; j--) for (let i = SIDE - 1; i >= 0; i--) pass(i, j, -1);
    return far;
  }
}
