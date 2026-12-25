// The car: arcade physics at a fixed step, no rendering and no allocation.
import { nearestPoint, RAIL, ROAD, type Track } from "./track";

export type Input = { throttle: number; brake: number; steer: number; handbrake: boolean };

export const DT = 1 / 120;

// How the car feels. More grip: it holds the road; less: it slides.
const GRIP = 15; // m/s², sideways
const DRIFT_GRIP = 6; // with the handbrake
const TORQUE = 10.5; // m/s², at low speed
const POWER = 340; // sets the acceleration at high speed
const DRAG = 0.0014; // with POWER, sets the top speed
const BRAKES = 17; // m/s²

const WHEELBASE = 2.6;
const GRAVITY = 9.81;
const HALF_WIDTH = 0.95;
const HALF_LENGTH = 2.15;
const RAIL_DEPTH = 0.15;

export const clamp = (v: number, a: number, b: number) => Math.max(a, Math.min(b, v));

export class Car {
  readonly track: Track;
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
  hit = 0; // speed of the last contact, with a rail or a car; cleared by the reader
  index = 0; // nearest point of the centre line
  progress = 0; // metres since the start line; a lap is `track.length`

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
    const sin = Math.sin(this.yaw);
    const cos = Math.cos(this.yaw);
    let along = this.vx * sin + this.vz * cos;
    let across = this.vx * cos - this.vz * sin;

    const push = this.acceleration(input, along, sin, cos);
    this.turn(input, along);
    along += push * DT;
    // the tyres bring the sideways speed back to zero, as fast as the grip allows
    const grip = input.handbrake ? DRIFT_GRIP : GRIP;
    across -= clamp(across * 9, -grip, grip) * DT;

    // velocity keeps its direction while the car turns: this is what makes it slide
    this.vx = along * sin + across * cos;
    this.vz = along * cos - across * sin;
    this.x += this.vx * DT;
    this.z += this.vz * DT;
    this.advance();
    this.hitRail();
    this.forward = this.vx * Math.sin(this.yaw) + this.vz * Math.cos(this.yaw);
    this.lateral = this.vx * Math.cos(this.yaw) - this.vz * Math.sin(this.yaw);
  }

  /** Engine, brakes, air, rolling, gravel and slope, in m/s² along the car. */
  private acceleration(input: Input, along: number, sin: number, cos: number) {
    const { tangent } = this.track;
    const speed = Math.abs(along);
    let a = input.throttle * Math.min(TORQUE, POWER / Math.max(speed, 1));
    if (input.brake > 0) {
      const reversing = along <= 0.5;
      if (!reversing) a -= BRAKES * input.brake;
      else if (along > -9) a -= 5 * input.brake;
    }
    a -= DRAG * along * speed + Math.sign(along) * Math.min(0.5, speed);
    if (input.handbrake) a -= Math.sign(along) * Math.min(3.5, speed);
    if (Math.abs(this.offset) > ROAD) a -= 0.12 * along;
    const i = this.index * 3;
    const uphill = tangent[i + 1] * (sin * tangent[i] + cos * tangent[i + 2]);
    return a - GRAVITY * uphill;
  }

  /** Less lock at speed, and never more than the tyres can hold. */
  private turn(input: Input, along: number) {
    const speed = Math.abs(along);
    this.steer += clamp(input.steer - this.steer, -5 * DT, 5 * DT);
    const lock = 0.6 / (1 + speed / 16);
    const max = (GRIP * (input.handbrake ? 1.5 : 1)) / Math.max(speed, 4);
    const rate = clamp((along / WHEELBASE) * Math.tan(this.steer * lock), -max, max);
    this.yawRate += (rate - this.yawRate) * Math.min(1, 10 * DT);
    this.yaw += this.yawRate * DT;
  }

  private advance() {
    const { n, step } = this.track;
    const before = this.index;
    this.locate();
    let moved = this.index - before;
    if (moved > n / 2) moved -= n;
    if (moved < -n / 2) moved += n;
    this.progress += moved * step;
  }

  /** Where the car is on the road: nearest point, offset, height and pitch. */
  private locate() {
    const { n, road, tangent, step } = this.track;
    this.index = nearestPoint(this.track, this.x, this.z, this.index);
    const i = this.index * 3;
    const dx = this.x - road[i];
    const dz = this.z - road[i + 2];
    const along = dx * tangent[i] + dz * tangent[i + 2];
    this.offset = dx * tangent[i + 2] - dz * tangent[i];
    // height between two points, so that the car does not climb in steps
    const next = along >= 0 ? (this.index + 1) % n : (this.index + n - 1) % n;
    const t = Math.min(1, Math.abs(along) / step);
    this.y = road[i + 1] + (road[next * 3 + 1] - road[i + 1]) * t;
    const heading = Math.sin(this.yaw) * tangent[i] + Math.cos(this.yaw) * tangent[i + 2];
    this.pitch += (-Math.atan(tangent[i + 1]) * heading - this.pitch) * 0.08;
  }

  /** The corners of the car, not its middle: across the road, it reaches further. */
  private hitRail() {
    const { tangent } = this.track;
    const i = this.index * 3;
    const side = Math.sign(this.offset);
    const flat = Math.hypot(tangent[i], tangent[i + 2]);
    const nx = (tangent[i + 2] / flat) * side; // outwards
    const nz = (-tangent[i] / flat) * side;
    const [sin, cos] = [Math.sin(this.yaw), Math.cos(this.yaw)];
    const outwards = sin * nx + cos * nz; // of the nose: 1 is straight at the rail
    const along = cos * nx - sin * nz;
    const reach = HALF_WIDTH * Math.abs(along) + HALF_LENGTH * Math.abs(outwards);
    const over = Math.abs(this.offset) + reach - (RAIL - RAIL_DEPTH);
    if (over <= 0) return;
    this.x -= nx * over;
    this.z -= nz * over;
    const out = this.vx * nx + this.vz * nz;
    if (out <= 0) return;
    this.hit = Math.max(this.hit, out);
    const scrub = 1 - Math.min(0.25, out * 0.02);
    this.vx = (this.vx - nx * out * 1.25) * scrub;
    this.vz = (this.vz - nz * out * 1.25) * scrub;
    // the corner that touched is pushed back: the car comes parallel to the rail
    const turn = Math.sign(outwards * along) * Math.min(1, Math.abs(outwards) * 4) * out * 0.3;
    this.yawRate = clamp(this.yawRate - turn, -2.5, 2.5);
  }
}
