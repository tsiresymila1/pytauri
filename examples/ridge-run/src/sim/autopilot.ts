// Drives by itself: behind the menu, and in the end-to-end test.
import { type Car, clamp, type Input } from "./car";

const CORNERING = 9; // m/s² it accepts in a bend, and when braking for one
const HORIZON = 140; // metres it looks ahead

export function autopilot(car: Car, out: Input) {
  const target = targetSpeed(car);
  const speed = Math.max(0, car.forward);
  out.steer = clamp(angleToRoad(car, speed) * 4, -1, 1);
  out.throttle = speed < target ? 1 : 0;
  out.brake = speed > target + 1.5 ? 1 : 0;
  out.handbrake = false;
}

/** From the nose of the car to a point of the road further on. */
function angleToRoad(car: Car, speed: number) {
  const { n, road, step } = car.track;
  const ahead = Math.max(2, Math.round((5 + speed * 0.45) / step));
  const j = ((car.index + ahead) % n) * 3;
  const angle = Math.atan2(road[j] - car.x, road[j + 2] - car.z) - car.yaw;
  return Math.atan2(Math.sin(angle), Math.cos(angle)); // the short way round
}

/** The slowest speed the road ahead asks for, given the distance left to brake. */
function targetSpeed(car: Car) {
  const { n, curvature, step } = car.track;
  let target = 70;
  for (let k = 0; k * step < HORIZON; k++) {
    const bend = Math.max(Math.abs(curvature[(car.index + k) % n]), 1e-4);
    target = Math.min(target, Math.sqrt(CORNERING / bend + 2 * CORNERING * k * step));
  }
  return target;
}
