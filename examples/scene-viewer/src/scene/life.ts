// What moves by itself: people walk, cars drive, plants bend in the wind.
import * as THREE from "three/webgpu";
import {
  attribute,
  cos,
  float,
  positionGeometry,
  positionLocal,
  sin,
  smoothstep,
  uniform,
  vec3,
} from "three/tsl";
import type { Placed } from "./placed";

const PEOPLE = ["person-standing", "person-walking", "woman", "child"];
const PLANTS = ["tree", "wide-tree", "hedge", "potted-plant", "plant:grass", "plant:flowers"];
const PACE: Record<string, number> = { car: 8, child: 1.1 }; // metres per second
const STRIDE = 4.4; // radians per metre walked
const CLOSED = 1; // metres: a way that ends this near its start is a loop

/** The same as `Life.walking`, without a graphics card: the body in the middle of its step.
 * `height`: of the model, in metres. */
export function posed(body: THREE.BufferGeometry, height: number, phase: number, amount: number) {
  const { smoothstep } = THREE.MathUtils;
  const falling = (v: number, high: number, low: number) => 1 - smoothstep(v, low, high);
  const scale = height / 1.78;
  const own = body.clone();
  const { position } = own.attributes;
  for (let i = 0; i < position.count; i++) {
    const p = new THREE.Vector3().fromBufferAttribute(position, i).divideScalar(scale);
    const side = p.x > 0 ? 1 : -1;
    const swing = Math.sin(phase) * side * 0.46 * amount;
    const lift = Math.max(0, -Math.cos(phase) * side) * 0.95 * amount;
    const leg = falling(p.y, 0.94, 0.8);
    const far = smoothstep(Math.abs(p.x), 0.17, 0.2);
    const hand = p.y > 0.72 ? far : 0;
    const arm = far * falling(p.y, 1.42, 1.3) * (1 - leg);
    // each weight is read on the body that still stands, before any joint bends
    for (const [y, angle] of [
      [0.5, lift * falling(p.y, 0.54, 0.44)],
      [0.92, swing * leg * (1 - hand)],
      [1.37, swing * -0.85 * Math.max(arm, hand)],
    ]) {
      const [dy, dz, s, c] = [p.y - y, p.z, Math.sin(angle), Math.cos(angle)];
      p.setY(dy * c + dz * s + y).setZ(dz * c - dy * s);
    }
    p.multiplyScalar(scale);
    position.setXYZ(i, p.x, p.y + Math.cos(phase * 2) * 0.018 * amount, p.z);
  }
  return own;
}

/** Four numbers for each object: where it is in its step, how much it walks, its turn. */
export const GAIT = "gait";

export const walks = (kind: string) => PEOPLE.includes(kind);
export const sways = (kind: string) => PLANTS.includes(kind);
export const canMove = (kind: string) => walks(kind) || kind === "car";

export class Life {
  on = true;
  /** Is there something that moves? Set by `Objects`. */
  busy = false;
  readonly time = uniform(0);
  /** After each step. */
  onStep = () => {};

  get moving() {
    return this.on && this.busy;
  }

  step(seconds: number) {
    if (!this.moving) return;
    this.time.value += seconds;
    this.onStep();
  }

  /** Where it is on its way now, and how far it has gone. */
  place(item: Placed): { position: THREE.Vector3; turn: number; walked: number } | null {
    if (item.way.length < 2) return null;
    const loop = item.way[0].distanceTo(item.way.at(-1)!) < CLOSED && item.way.length > 3;
    const points = loop ? item.way.slice(0, -1) : item.way;
    const curve = new THREE.CatmullRomCurve3(points, loop, "centripetal");
    const length = curve.getLength();
    const walked = this.time.value * (PACE[item.kind] ?? 1.35);
    // people come back; a car leaves, and another one comes
    const back = !loop && walks(item.kind) && walked % (2 * length) > length;
    const part = back ? 1 - (walked % length) / length : (walked % length) / length;
    const way = curve.getTangentAt(part).multiplyScalar(back ? -1 : 1);
    return { position: curve.getPointAt(part), turn: Math.atan2(way.x, way.z), walked };
  }

  /** The four numbers of `GAIT`. A walker that stays there is stopped in the middle of a step. */
  gait({ kind, turn, size }: Placed, walked: number | null): [number, number, number, number] {
    const still = kind === "person-walking" ? 0.8 : 0;
    const step = walked === null ? Math.PI / 2 : walked * STRIDE;
    return [step, walked === null ? still : 1, Math.sin(turn) * size.x, Math.cos(turn) * size.x];
  }

  /** For the shaders: a body that walks. `height`: of the model, in metres. */
  walking(height: number): THREE.Node<"vec3"> {
    const [phase, amount, sine, cosine] = ["x", "y", "z", "w"].map(
      (c) => attribute<"vec4">(GAIT, "vec4")[c as "x"],
    );
    const scale = height / 1.78;
    const p = positionGeometry.div(scale);
    const side = p.x.greaterThan(0).select(float(1), -1);
    const swing = sin(phase).mul(side).mul(0.46).mul(amount);
    const lift = cos(phase).mul(side).negate().max(0).mul(0.95).mul(amount);
    const about = (y: number, angle: THREE.Node<"float">, from: THREE.Node<"vec3">) => {
      const [dy, dz] = [from.y.sub(y), from.z];
      const [s, c] = [sin(angle), cos(angle)];
      return vec3(from.x, dy.mul(c).add(dz.mul(s)).add(y), dz.mul(c).sub(dy.mul(s)));
    };
    const leg = smoothstep(0.94, 0.8, p.y);
    const knee = smoothstep(0.54, 0.44, p.y);
    const arm = smoothstep(0.17, 0.2, p.x.abs())
      .mul(smoothstep(1.42, 1.3, p.y))
      .mul(leg.oneMinus());
    const hand = smoothstep(0.17, 0.2, p.x.abs()).mul(p.y.greaterThan(0.72).select(1, 0));
    const bent = about(0.5, lift.mul(knee), p);
    const legs = about(0.92, swing.mul(leg).mul(hand.oneMinus()), bent);
    const all = about(1.37, swing.mul(-0.85).mul(arm.max(hand)), legs);
    const moved = all.sub(p).mul(scale);
    const bob = cos(phase.mul(2)).mul(0.018).mul(amount);
    return positionLocal.add(
      vec3(
        moved.x.mul(cosine).add(moved.z.mul(sine)),
        moved.y.add(bob),
        moved.z.mul(cosine).sub(moved.x.mul(sine)),
      ),
    );
  }

  /** For the shaders: a plant in the wind. */
  swaying(height: number): THREE.Node<"vec3"> {
    const high = positionGeometry.y.div(Math.max(0.6, height)).max(0);
    const place = positionLocal.x.add(positionLocal.z);
    const gust = sin(this.time.mul(1.3).add(place.mul(0.35))).add(
      sin(this.time.mul(3.1).add(place.mul(1.7))).mul(0.35),
    );
    const bend = high
      .mul(high)
      .mul(gust)
      .mul(Math.min(0.09, height * 0.05));
    return positionLocal.add(vec3(bend, 0, bend.mul(0.6)));
  }
}
