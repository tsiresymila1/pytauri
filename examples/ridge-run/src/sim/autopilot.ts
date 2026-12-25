// Drives by itself: behind the menu, and in the end-to-end test. Its eyes also serve assist.ts.
import { type Car, clamp, type Input } from "./car";
import { besideRoad } from "./track";

const CORNERING = 9; // m/s² it accepts in a bend, and when braking for one
const HORIZON = 140; // metres it looks ahead

/** What the autopilot must respect besides the road. */
export type Orders = { offset: number; limit: number }; // metres left of the centre, m/s

export function autopilot(
  car: Car,
  out: Input,
  { offset, limit }: Orders = { offset: 0, limit: Infinity },
) {
  const target = Math.min(limit, targetSpeed(car));
  const speed = Math.max(0, car.forward);
  out.steer = clamp(angleToRoad(car, speed, offset) * 4, -1, 1);
  out.throttle = speed < target ? 1 : 0;
  out.brake = speed > target + 1.5 ? 1 : 0;
  out.handbrake = false;
}

/** From the nose of the car to a point of the road further on. */
export function angleToRoad(car: Car, speed: number, offset: number) {
  const { n, step } = car.track;
  const ahead = Math.max(2, Math.round((5 + speed * 0.45) / step));
  const [x, , z] = besideRoad(car.track, (car.index + ahead) % n, offset, 0);
  const angle = Math.atan2(x - car.x, z - car.z) - car.yaw;
  return Math.atan2(Math.sin(angle), Math.cos(angle)); // the short way round
}

/** The slowest speed the road ahead asks for, given the distance left to brake. */
export function targetSpeed(car: Car) {
  const { n, curvature, step } = car.track;
  let target = 70;
  for (let k = 0; k * step < HORIZON; k++) {
    const bend = Math.max(Math.abs(curvature[(car.index + k) % n]), 1e-4);
    target = Math.min(target, Math.sqrt(CORNERING / bend + 2 * CORNERING * k * step));
  }
  return target;
}
