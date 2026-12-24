// The lamps. Shadow maps for each would cost too much: instead a lamp knows the room it is
// in, a box measured from wall to wall, and lights nothing outside of it.
import * as THREE from "three/webgpu";
import type { Triangles } from "./triangles";
import {
  Fn,
  If,
  int,
  ivec3,
  normalWorld,
  positionWorld,
  smoothstep,
  texture3D,
  uniform,
  uniformArray,
  vec3,
} from "three/tsl";

const MOST = 64;
const SIDE = 40; // pieces of the space, along each side
const FAR = 30; // metres: where a room without a wall ends
const SKIN = 0.12; // metres: the face of a wall is still in the room
const SPOT = 0.72; // cosine of the angle of a spot

export type Lamp = {
  position: THREE.Vector3;
  /** 1 is a bulb of a living room. */
  power: number;
  /** Kelvin. */
  warmth: number;
  spot: boolean;
};

export class Lamps {
  private readonly places = vectors(); // w: 1 for a spot
  private readonly colors = vectors();
  private readonly lows = vectors();
  private readonly highs = vectors();
  /** For each piece of the space, the four lamps that light it most: 0, or a number from 1. */
  private readonly near = new THREE.Data3DTexture(new Uint8Array(SIDE ** 3 * 4), SIDE, SIDE, SIDE);
  private readonly corner = uniform(new THREE.Vector3());
  private readonly size = uniform(new THREE.Vector3(1, 1, 1));

  /** `room`: how far the walls are, from a point. */
  set(lamps: Lamp[], room: (from: THREE.Vector3) => THREE.Box3) {
    const kept = lamps.slice(0, MOST);
    const rooms = kept.map(({ position, power, warmth, spot }, i) => {
      const box = room(position).expandByScalar(SKIN);
      const { r, g, b } = colorOf(warmth);
      this.places.array![i] = new THREE.Vector4(...position.toArray(), Number(spot));
      this.colors.array![i] = new THREE.Vector4(r, g, b, 0).multiplyScalar(power * 11);
      this.lows.array![i] = new THREE.Vector4(...box.min.toArray(), 0);
      this.highs.array![i] = new THREE.Vector4(...box.max.toArray(), 0);
      return box;
    });
    this.sort(kept, rooms);
  }

  /** For the shaders: the light that comes to this point from the lamps. */
  readonly light = Fn(() => {
    const sum = vec3(0).toVar();
    const place = positionWorld.sub(this.corner).div(this.size);
    const within = place.greaterThan(0).all().and(place.lessThan(1).all());
    If(within, () => {
      const near = texture3D(this.near)
        .load(ivec3(place.mul(SIDE)))
        .mul(255)
        .add(0.5)
        .toVar();
      for (const own of [near.x, near.y, near.z, near.w])
        If(own.greaterThan(1), () => {
          sum.addAssign(this.from(int(own).sub(1)));
        });
    });
    return sum.div(Math.PI);
  });

  /** The light of one lamp. */
  private from(lamp: THREE.Node<"int">) {
    const low = this.lows.element(lamp).xyz;
    const high = this.highs.element(lamp).xyz;
    const inside = positionWorld.greaterThan(low).all().and(positionWorld.lessThan(high).all());
    const place = this.places.element(lamp);
    const way = place.xyz.sub(positionWorld);
    const distance = way.length();
    const towards = way.div(distance);
    const facing = normalWorld.dot(towards).max(0);
    const cone = place.w.greaterThan(0.5).select(smoothstep(SPOT, SPOT + 0.14, towards.y), 1);
    const strength = facing.mul(cone).div(distance.mul(distance).add(0.06));
    return this.colors.element(lamp).xyz.mul(inside.select(strength, 0));
  }

  /** Which lamps matter where. */
  private sort(lamps: Lamp[], rooms: THREE.Box3[]) {
    const data = this.near.image.data as Uint8Array;
    data.fill(0);
    this.near.needsUpdate = true;
    if (!lamps.length) return;
    const all = new THREE.Box3();
    for (const box of rooms) all.union(box);
    this.corner.value.copy(all.min);
    all.getSize(this.size.value);
    const step = this.size.value.clone().divideScalar(SIDE);
    const cell = new THREE.Box3();
    const middle = new THREE.Vector3();
    for (let i = 0; i < SIDE ** 3; i++) {
      const [x, y, z] = [i % SIDE, Math.floor(i / SIDE) % SIDE, Math.floor(i / SIDE ** 2)];
      cell.min.set(x, y, z).multiply(step).add(all.min);
      cell.max.copy(cell.min).add(step);
      cell.getCenter(middle);
      const here = lamps.flatMap(({ position, power }, lamp) =>
        rooms[lamp].intersectsBox(cell)
          ? [{ lamp, light: power / (position.distanceToSquared(middle) + 0.1) }]
          : [],
      );
      here.sort((a, b) => b.light - a.light);
      here.slice(0, 4).forEach(({ lamp }, k) => (data[i * 4 + k] = lamp + 1));
    }
  }
}

const vectors = () =>
  uniformArray<"vec4">(
    Array.from({ length: MOST }, () => new THREE.Vector4()),
    "vec4",
  );

/** A warm bulb is 2700 K, daylight 6500 K. After Tanner Helland. */
export function colorOf(kelvin: number) {
  const t = kelvin / 100;
  const red = t <= 66 ? 255 : 329.7 * (t - 60) ** -0.1332;
  const green = t <= 66 ? 99.47 * Math.log(t) - 161.1 : 288.1 * (t - 60) ** -0.0755;
  const blue = t >= 66 ? 255 : t <= 19 ? 0 : 138.5 * Math.log(t - 10) - 305;
  const [r, g, b] = [red, green, blue].map((v) => Math.min(255, Math.max(0, v)) / 255);
  const color = new THREE.Color().setRGB(r, g, b, THREE.SRGBColorSpace);
  return color.lerp(new THREE.Color(1, 1, 1), 0.3); // the eye gets used to it
}

/** The box around a point: how far things are, in the six directions. */
export function roomAround(from: THREE.Vector3, triangles: Triangles): THREE.Box3 {
  const reach = (x: number, y: number, z: number) => {
    const way = new THREE.Vector3(x, y, z);
    // several rays: one may leave by a window or meet a lamp shade
    const aside = new THREE.Vector3(y, z, x).multiplyScalar(0.35);
    const other = new THREE.Vector3().crossVectors(way, aside);
    const starts = [
      new THREE.Vector3(),
      aside,
      aside.clone().negate(),
      other,
      other.clone().negate(),
    ];
    const distances = starts.map(
      (start) => triangles.hit(start.add(from), way, FAR)?.distance ?? FAR,
    );
    return distances.sort((a, b) => a - b)[2];
  };
  const high = new THREE.Vector3(reach(1, 0, 0), reach(0, 1, 0), reach(0, 0, 1));
  const low = new THREE.Vector3(reach(-1, 0, 0), reach(0, -1, 0), reach(0, 0, -1));
  return new THREE.Box3(from.clone().sub(low), from.clone().add(high));
}
