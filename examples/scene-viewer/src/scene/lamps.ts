// The lamps. Shadow maps for each would cost too much: instead a lamp knows the room it is
// in, a box measured from wall to wall, and lights nothing outside of it.
import * as THREE from "three/webgpu";
import {
  Fn,
  float,
  If,
  int,
  Loop,
  normalWorld,
  positionWorld,
  smoothstep,
  uniform,
  uniformArray,
  vec3,
} from "three/tsl";

const MOST = 32;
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
  private readonly count = uniform(0, "int");
  private readonly places = vectors(); // w: 1 for a spot
  private readonly colors = vectors();
  private readonly lows = vectors();
  private readonly highs = vectors();

  /** `room`: how far the walls are, from a point. */
  set(lamps: Lamp[], room: (from: THREE.Vector3) => THREE.Box3) {
    const kept = lamps.slice(0, MOST);
    this.count.value = kept.length;
    kept.forEach(({ position, power, warmth, spot }, i) => {
      const { min, max } = room(position);
      const { r, g, b } = colorOf(warmth);
      this.places.array![i] = new THREE.Vector4(...position.toArray(), Number(spot));
      this.colors.array![i] = new THREE.Vector4(r, g, b, 0).multiplyScalar(power * 11);
      this.lows.array![i] = new THREE.Vector4(...min.addScalar(-SKIN).toArray(), 0);
      this.highs.array![i] = new THREE.Vector4(...max.addScalar(SKIN).toArray(), 0);
    });
  }

  /** For the shaders: the light that comes to this point from all the lamps. */
  readonly light = Fn(() => {
    const sum = vec3(0).toVar();
    Loop({ start: int(0), end: this.count, type: "int" }, ({ i }) => {
      const [low, high] = [this.lows.element(i).xyz, this.highs.element(i).xyz];
      const inside = positionWorld.greaterThan(low).all().and(positionWorld.lessThan(high).all());
      If(inside, () => {
        const place = this.places.element(i);
        const way = place.xyz.sub(positionWorld);
        const distance = way.length();
        const towards = way.div(distance);
        const facing = normalWorld.dot(towards).max(0);
        const cone = place.w.greaterThan(0.5).select(smoothstep(SPOT, SPOT + 0.14, towards.y), 1);
        const near = float(1).div(distance.mul(distance).add(0.06));
        sum.addAssign(this.colors.element(i).xyz.mul(facing).mul(cone).mul(near));
      });
    });
    return sum.div(Math.PI);
  });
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
export function roomAround(from: THREE.Vector3, model: THREE.Object3D): THREE.Box3 {
  const ray = new THREE.Raycaster();
  const reach = (way: THREE.Vector3) => {
    // several rays: one may leave by a window or meet a lamp shade
    const aside = new THREE.Vector3(way.y, way.z, way.x).multiplyScalar(0.35);
    const other = new THREE.Vector3().crossVectors(way, aside);
    const starts = [
      new THREE.Vector3(),
      aside,
      aside.clone().negate(),
      other,
      other.clone().negate(),
    ];
    const distances = starts.map((start) => {
      ray.set(from.clone().add(start), way);
      ray.far = FAR;
      const hit = ray
        .intersectObject(model, true)
        .find((h) => h.object.visible && h.distance > 0.02);
      return hit?.distance ?? FAR;
    });
    return distances.sort((a, b) => a - b)[2];
  };
  const [x, y, z] = [
    new THREE.Vector3(1, 0, 0),
    new THREE.Vector3(0, 1, 0),
    new THREE.Vector3(0, 0, 1),
  ];
  const high = new THREE.Vector3(reach(x), reach(y), reach(z));
  const low = new THREE.Vector3(reach(x.negate()), reach(y.negate()), reach(z.negate()));
  return new THREE.Box3(from.clone().sub(low), from.clone().add(high));
}
