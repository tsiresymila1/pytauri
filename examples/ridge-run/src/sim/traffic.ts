// The other vehicles: each keeps its lane, its distance, and stops at the red lights.
import type { Car } from "./car";
import type { Lights } from "./lights";
import type { Pose } from "./pose";
import { ahead, besideRoad, inTown, type Track } from "./track";

export type Kind = "saloon" | "van";

export type Vehicle = Pose & {
  kind: Kind;
  tint: number; // 0 to 1: which colour
  way: 1 | -1; // -1: comes the other way
  s: number; // metres from the start line
  speed: number;
  cruise: number; // the speed its driver likes
  shove: number; // metres out of its lane, after a shock
  braking: boolean;
  pitch: number;
};

export const LANE = 2.8; // metres from the centre line; they drive on the right
export const TOWN_LIMIT = 50 / 3.6;
const ACCELERATION = 1.8; // m/s²
const BRAKING = 3;
const KEEP = 7; // metres between the middles of two cars standing still
const CORNERING = 3.2; // m/s²

export class Traffic {
  readonly vehicles: Vehicle[] = [];
  private readonly track: Track;
  private readonly lights: Lights;
  private readonly count: number;

  constructor(track: Track, lights: Lights, count: number) {
    this.track = track;
    this.lights = lights;
    this.count = count;
    this.reset();
  }

  /** The same places at each start: everybody drives the same race. */
  reset() {
    const { length } = this.track;
    const random = generator(this.track.n);
    this.vehicles.length = 0;
    for (let i = 0; i < this.count; i++) {
      const way = i % 2 ? 1 : -1;
      const s = ((i + 0.6 + random() * 0.5) / (this.count + 0.6)) * length;
      const kind = random() < 0.3 ? "van" : "saloon";
      const cruise = (kind === "van" ? 17 : 19) + random() * 5;
      const vehicle = { kind, way, s, cruise, tint: random(), speed: cruise * 0.7 } as Vehicle;
      this.vehicles.push(this.place(Object.assign(vehicle, { shove: 0, braking: false })));
    }
  }

  step(dt: number, player: Car) {
    const playerAt = { s: player.progress, way: 1 as const, speed: player.forward };
    for (const v of this.vehicles) {
      const inLane = Math.abs(player.offset + v.way * LANE) < 2.1;
      const limit = Math.min(v.cruise, this.roadSpeed(v.s));
      let a = ACCELERATION * (1 - (v.speed / limit) ** 4);
      const obstacles = inLane ? [...this.vehicles, playerAt] : this.vehicles;
      for (const other of obstacles) {
        if (other === v || (other !== playerAt && other.way !== v.way)) continue;
        a = Math.min(a, follow(v, this.gap(v, other.s) - KEEP, v.way * other.way * other.speed));
      }
      a = Math.min(a, follow(v, this.lights.stopAhead(v.s, v.way, v.speed) - 2.4, 0));
      v.braking = a < -0.7 || v.speed < 0.3;
      v.speed = Math.max(0, v.speed + Math.max(-9, a) * dt);
      v.s = ahead(this.track, 0, v.s + v.way * v.speed * dt);
      v.shove *= Math.exp(-0.7 * dt);
      this.place(v);
    }
  }

  /** The speed that keeps the player out of trouble in the right lane. */
  safeSpeed(player: Car): number {
    const { progress: s, forward: speed } = player;
    let safe = this.count ? this.roadSpeed(s) * 1.25 : Infinity;
    const brakeFor = (gap: number, itsSpeed: number) => {
      // too close: slower than it, until there is room again
      const reached = gap > 0 ? Math.sqrt(gap * 8 + itsSpeed ** 2) : itsSpeed + gap;
      safe = Math.min(safe, Math.max(0, reached - 1.5)); // the autopilot brakes 1.5 m/s late
    };
    for (const v of this.vehicles)
      if (v.way > 0) brakeFor(this.gap({ s, way: 1 }, v.s) - 11, v.speed);
    brakeFor(this.lights.stopAhead(s, 1, speed) - 3, 0);
    return safe;
  }

  private gap({ s, way }: { s: number; way: 1 | -1 }, other: number) {
    return way > 0 ? ahead(this.track, s, other) : ahead(this.track, other, s);
  }

  private roadSpeed(s: number) {
    const { n, step, curvature } = this.track;
    const i = Math.floor(ahead(this.track, 0, s) / step) % n;
    const bend = Math.sqrt(CORNERING / Math.max(Math.abs(curvature[i]), 1e-3));
    return inTown(this.track, i) ? Math.min(bend, TOWN_LIMIT) : bend;
  }

  private place(v: Vehicle): Vehicle {
    const { n, step, tangent } = this.track;
    const i = Math.floor(v.s / step) % n;
    const j = (i + 1) % n;
    const t = v.s / step - Math.floor(v.s / step);
    const offset = -v.way * LANE + v.shove;
    const a = besideRoad(this.track, i, offset, 0);
    const b = besideRoad(this.track, j, offset, 0);
    const mix = (k: number) => a[k] + (b[k] - a[k]) * t;
    const slope = (k: number) => tangent[i * 3 + k] + (tangent[j * 3 + k] - tangent[i * 3 + k]) * t;
    v.x = mix(0);
    v.y = mix(1);
    v.z = mix(2);
    v.yaw = Math.atan2(slope(0) * v.way, slope(2) * v.way);
    v.pitch = -Math.atan(slope(1)) * v.way;
    return v;
  }
}

/** Intelligent driver model: a comfortable distance to what is `gap` metres ahead. */
function follow(v: Vehicle, gap: number, itsSpeed: number) {
  const closing = v.speed - itsSpeed;
  const wanted =
    1.5 + v.speed * 1.1 + (v.speed * closing) / (2 * Math.sqrt(ACCELERATION * BRAKING));
  return ACCELERATION * (1 - (Math.max(0, wanted) / Math.max(gap, 0.3)) ** 2);
}

/** Random numbers that are the same every time (mulberry32). */
function generator(seed: number) {
  let a = seed;
  return () => {
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}
