// The car: arcade physics at a fixed step, no rendering and no allocation.
import { RAIL, ROAD, type Track } from "./track";

export type Input = { throttle: number; brake: number; steer: number; handbrake: boolean };

export const DT = 1 / 120;
const WHEELBASE = 2.6;
const GRIP = 15; // m/s², lateral
const DRIFT_GRIP = 6;
const LIMIT = RAIL - 1.1; // the side of the car touches the rail

const clamp = (v: number, a: number, b: number) => Math.max(a, Math.min(b, v));

export class Car {
  x = 0;
  y = 0;
  z = 0;
  yaw = 0;
  pitch = 0;
  vx = 0;
  vz = 0;
  steer = 0; // smoothed, -1..1, positive to the left
  yawRate = 0;
  forward = 0; // m/s along the car
  lateral = 0; // m/s to the left: the slide
  offset = 0; // metres left of the centre line
  hit = 0; // speed of the last contact with a rail, cleared by the reader
  index = 0; // nearest point of the centre line
  progress = 0; // metres since the start line; a lap is `n * step`

  readonly track: Track;

  constructor(track: Track) {
    this.track = track;
    this.reset(-4);
  }

  /** Put the car on the road at point `at`, standing still. */
  reset(at: number) {
    const { n, road, tangent, step } = this.track;
    this.index = ((at % n) + n) % n;
    const i = this.index * 3;
    this.x = road[i];
    this.z = road[i + 2];
    this.yaw = Math.atan2(tangent[i], tangent[i + 2]);
    this.vx = this.vz = this.steer = this.yawRate = this.forward = this.lateral = 0;
    this.locate();
    this.progress = at * step;
  }

  step(input: Input) {
    const { tangent } = this.track;
    const sin = Math.sin(this.yaw);
    const cos = Math.cos(this.yaw);
    let vf = this.vx * sin + this.vz * cos;
    let vl = this.vx * cos - this.vz * sin;
    const speed = Math.abs(vf);

    // engine limited by its torque, then by its power; air drag sets the top speed
    let a = input.throttle * Math.min(10.5, 340 / Math.max(speed, 1));
    if (input.brake > 0) a -= vf > 0.5 ? 17 * input.brake : vf > -9 ? 5 * input.brake : 0;
    a -= 0.0014 * vf * speed + Math.sign(vf) * Math.min(0.5, speed);
    if (input.handbrake) a -= Math.sign(vf) * Math.min(3.5, speed);
    if (Math.abs(this.offset) > ROAD) a -= 0.12 * vf; // gravel
    const i = this.index * 3;
    const along = sin * tangent[i] + cos * tangent[i + 2];
    a -= 9.81 * tangent[i + 1] * along;

    // steering: less lock at speed, and never more than the tyres can hold
    this.steer += clamp(input.steer - this.steer, -5 * DT, 5 * DT);
    const grip = input.handbrake ? DRIFT_GRIP : GRIP;
    const lock = 0.6 / (1 + speed / 16);
    let rate = (vf / WHEELBASE) * Math.tan(this.steer * lock);
    const max = (GRIP * (input.handbrake ? 1.5 : 1)) / Math.max(speed, 4);
    rate = clamp(rate, -max, max);
    this.yawRate += (rate - this.yawRate) * Math.min(1, 10 * DT);
    this.yaw += this.yawRate * DT;

    // the tyres bring the sideways speed back to zero, as fast as the grip allows
    vf += a * DT;
    vl -= clamp(vl * 9, -grip, grip) * DT;
    // velocity keeps its direction while the car turns: this is what makes it slide
    this.vx = vf * sin + vl * cos;
    this.vz = vf * cos - vl * sin;
    this.x += this.vx * DT;
    this.z += this.vz * DT;

    const before = this.index;
    this.locate();
    const { n, step } = this.track;
    let moved = this.index - before;
    if (moved > n / 2) moved -= n;
    if (moved < -n / 2) moved += n;
    this.progress += moved * step;
    this.rail();
    const s = Math.sin(this.yaw);
    const c = Math.cos(this.yaw);
    this.forward = this.vx * s + this.vz * c;
    this.lateral = this.vx * c - this.vz * s;
  }

  /** Nearest point of the centre line (searched around the last one), offset and height. */
  private locate() {
    const { n, road, tangent } = this.track;
    let best = Infinity;
    let at = this.index;
    for (let k = -4; k <= 4; k++) {
      const j = (this.index + k + n) % n;
      const d = (this.x - road[j * 3]) ** 2 + (this.z - road[j * 3 + 2]) ** 2;
      if (d < best) {
        best = d;
        at = j;
      }
    }
    this.index = at;
    const i = at * 3;
    const dx = this.x - road[i];
    const dz = this.z - road[i + 2];
    const along = dx * tangent[i] + dz * tangent[i + 2];
    this.offset = dx * tangent[i + 2] - dz * tangent[i];
    // height between two points, so that the car does not climb in steps
    const next = along >= 0 ? (at + 1) % n : (at + n - 1) % n;
    const t = Math.min(1, Math.abs(along) / this.track.step);
    this.y = road[i + 1] + (road[next * 3 + 1] - road[i + 1]) * t;
    const heading = Math.sin(this.yaw) * tangent[i] + Math.cos(this.yaw) * tangent[i + 2];
    this.pitch += (-Math.atan(tangent[i + 1]) * heading - this.pitch) * 0.08;
  }

  private rail() {
    const over = Math.abs(this.offset) - LIMIT;
    if (over <= 0) return;
    const { tangent } = this.track;
    const i = this.index * 3;
    const side = Math.sign(this.offset);
    const nx = tangent[i + 2] * side; // outwards
    const nz = -tangent[i] * side;
    this.x -= nx * over;
    this.z -= nz * over;
    const out = this.vx * nx + this.vz * nz;
    if (out > 0) {
      this.hit = Math.max(this.hit, out);
      const scrub = 1 - Math.min(0.25, out * 0.02);
      this.vx = (this.vx - nx * out * 1.25) * scrub;
      this.vz = (this.vz - nz * out * 1.25) * scrub;
    }
  }
}

/** Drives by itself: behind the menu, and in the end-to-end test. */
export function autopilot(car: Car, out: Input): Input {
  const { n, road, curvature, step } = car.track;
  const speed = Math.max(0, car.forward);
  const ahead = car.index + Math.max(2, Math.round((5 + speed * 0.45) / step));
  const j = (ahead % n) * 3;
  let angle = Math.atan2(road[j] - car.x, road[j + 2] - car.z) - car.yaw;
  angle = Math.atan2(Math.sin(angle), Math.cos(angle));
  out.steer = clamp(angle * 4, -1, 1);
  // the slowest speed the road ahead asks for, given the braking distance
  let target = 70;
  for (let k = 0; k * step < 140; k++) {
    const c = Math.abs(curvature[(car.index + k) % n]);
    target = Math.min(target, Math.sqrt(9 / Math.max(c, 1e-4) + 2 * 9 * k * step));
  }
  out.throttle = speed < target ? 1 : 0;
  out.brake = speed > target + 1.5 ? 1 : 0;
  out.handbrake = false;
  return out;
}
