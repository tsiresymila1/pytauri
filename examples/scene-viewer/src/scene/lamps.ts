// The lamps. Shadow maps for each would cost too much: instead a lamp knows the room it is
// in, a box measured from wall to wall, and lights nothing outside of it.
import * as THREE from "three/webgpu";
import type { Triangles } from "./triangles";
import {
  Break,
  Fn,
  If,
  int,
  ivec3,
  Loop,
  normalWorld,
  positionWorld,
  smoothstep,
  texture3D,
  uniform,
  uniformArray,
  vec3,
} from "three/tsl";

const MOST = 128;
const SIDE = 40; // pieces of the space, along each side
const FAR = 30; // metres: where a room without a wall ends
const SKIN = 0.04; // metres: the face of a wall is in the room, not the back of a thin one
const THIN = 0.03; // metres: the same for a ceiling, that may be a roof
const SOFT = 1.4; // metres: where the room goes on, its light fades
const SAME = 0.08; // metres: rays that stop together met a wall
const GLOBE = 0.22; // a shade around the bulb: it does not burn the ceiling beside it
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
  /** On each side, over how many metres the light ends: at once on a wall. */
  private readonly softLows = vectors();
  private readonly softHighs = vectors();
  private rooms: THREE.Box3[] = [];
  /** For each piece of the space, the eight lamps that light it most, four in each: 0, or a
   * number from 1. */
  private readonly near = [0, 1].map(
    () => new THREE.Data3DTexture(new Uint8Array(SIDE ** 3 * 4), SIDE, SIDE, SIDE),
  );
  private readonly corner = uniform(new THREE.Vector3());
  private readonly size = uniform(new THREE.Vector3(1, 1, 1));

  /** `room`: how far the walls are, from a point. */
  set(lamps: Lamp[], room: (from: THREE.Vector3) => Around) {
    const kept = lamps.slice(0, MOST);
    const rooms = kept.map(({ position, power, warmth, spot }, i) => {
      const { box: walls, low, high } = room(position);
      const box = walls.expandByScalar(SKIN);
      this.softLows.array![i] = new THREE.Vector4(...low.toArray(), 0);
      this.softHighs.array![i] = new THREE.Vector4(...high.toArray(), 0);
      box.max.y += THIN - SKIN; // or it lights the tiles from above
      const { r, g, b } = colorOf(warmth);
      this.places.array![i] = new THREE.Vector4(...position.toArray(), Number(spot));
      this.colors.array![i] = new THREE.Vector4(r, g, b, 0).multiplyScalar(power * 11);
      this.lows.array![i] = new THREE.Vector4(...box.min.toArray(), 0);
      this.highs.array![i] = new THREE.Vector4(...box.max.toArray(), 0);
      return box;
    });
    this.rooms = rooms;
    this.sort(kept, rooms);
  }

  /** How much this point is in a room that is lit: 0 outside, 1 from a metre of its walls. */
  around({ x, y, z }: THREE.Vector3): number {
    let most = 0;
    for (const { min, max } of this.rooms) {
      if (max.x - min.x > FAR || max.z - min.z > FAR) continue; // not a room
      const deep = Math.min(x - min.x, max.x - x, y - min.y, max.y - y, z - min.z, max.z - z);
      most = Math.max(most, Math.min(1, deep));
    }
    return most;
  }

  /** For the shaders: the light that comes to this point from the lamps. */
  readonly light = Fn(() => {
    const sum = vec3(0).toVar();
    const place = positionWorld.sub(this.corner).div(this.size);
    const within = place.greaterThan(0).all().and(place.lessThan(1).all());
    If(within, () => {
      const at = ivec3(place.mul(SIDE));
      const [first, second] = this.near.map((map) =>
        texture3D(map).load(at).mul(255).add(0.5).toVar(),
      ) as unknown as { element(i: THREE.Node<"int">): THREE.Node<"float"> }[]; // not in the types
      // a loop, not eight copies: Windows takes long to compile those
      Loop(8, ({ i }) => {
        const at = i.bitAnd(3);
        const own = i.lessThan(4).select(first.element(at), second.element(at));
        If(own.lessThan(1), () => {
          Break(); // they come first
        });
        this.add(sum, int(own).sub(1));
      });
    });
    return sum.div(Math.PI);
  });

  /** The light of one lamp. */
  private add(sum: THREE.Node<"vec3">, lamp: THREE.Node<"int">) {
    const low = this.lows.element(lamp).xyz.toVar();
    const high = this.highs.element(lamp).xyz.toVar();
    If(positionWorld.greaterThan(low).all().and(positionWorld.lessThan(high).all()), () => {
      const place = this.places.element(lamp).toVar();
      const fromLow = positionWorld.sub(low).div(this.softLows.element(lamp).xyz).clamp(0, 1);
      const fromHigh = high.sub(positionWorld).div(this.softHighs.element(lamp).xyz).clamp(0, 1);
      const fade = fromLow.mul(fromHigh).toVar();
      const way = place.xyz.sub(positionWorld);
      const distance = way.length().toVar();
      const towards = way.div(distance).toVar();
      // a roof seen from above has ribs that look aside: a lamp under it does not light them
      const behind = normalWorld.y.greaterThan(0.05).and(towards.y.lessThan(0));
      const facing = behind.select(0, normalWorld.dot(towards).max(0));
      const cone = place.w.greaterThan(0.5).select(smoothstep(SPOT, SPOT + 0.14, towards.y), 1);
      const strength = facing.mul(cone).mul(fade.x).mul(fade.y).mul(fade.z);
      const light = strength.div(distance.mul(distance).add(GLOBE));
      sum.addAssign(this.colors.element(lamp).xyz.mul(light));
    });
  }

  /** Which lamps matter where. */
  private sort(lamps: Lamp[], rooms: THREE.Box3[]) {
    const maps = this.near.map((map) => map.image.data as Uint8Array);
    for (const map of this.near) (map.image.data as Uint8Array).fill(0);
    for (const map of this.near) map.needsUpdate = true;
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
      here.slice(0, 8).forEach(({ lamp }, k) => (maps[k >> 2][i * 4 + (k & 3)] = lamp + 1));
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

/** Around a lamp: its room, and over how many metres its light ends on each side. */
export type Around = { box: THREE.Box3; low: THREE.Vector3; high: THREE.Vector3 };

/** How far things are from a point, in the six directions. */
export function roomAround(from: THREE.Vector3, triangles: Triangles): Around {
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
    const distances = starts
      .map((start) => triangles.hit(start.add(from), way, FAR)?.distance ?? FAR)
      .sort((a, b) => a - b);
    const wall = distances[3] - distances[1] < SAME || y !== 0;
    // the room goes on there: a wall that is met later is as far as it goes
    return { far: distances[wall ? 2 : 3], soft: wall ? 1e-3 : SOFT };
  };
  const [east, up, south] = [reach(1, 0, 0), reach(0, 1, 0), reach(0, 0, 1)];
  const [west, down, north] = [reach(-1, 0, 0), reach(0, -1, 0), reach(0, 0, -1)];
  const vector = (what: "far" | "soft", ...sides: Record<"far" | "soft", number>[]) =>
    new THREE.Vector3(...(sides.map((s) => s[what]) as [number, number, number]));
  return {
    box: new THREE.Box3(
      from.clone().sub(vector("far", west, down, north)),
      from.clone().add(vector("far", east, up, south)),
    ),
    low: vector("soft", west, down, north),
    high: vector("soft", east, up, south),
  };
}
