// Shocks between the player and the other vehicles. Each one is two discs, front and rear.
import { type Car, clamp } from "./car";
import type { Vehicle } from "./traffic";

const RADIUS = 0.94;
const PLAYER = 1.2; // metres from the middle of the car to its discs
const SIZE = { saloon: { reach: 1.2, mass: 1 }, van: { reach: 1.55, mass: 1.7 } };
const BOUNCE = 0.25;

export function collide(car: Car, vehicles: Vehicle[]) {
  for (const v of vehicles) {
    if (Math.hypot(v.x - car.x, v.z - car.z) > 6) continue;
    for (const mine of [PLAYER, -PLAYER])
      for (const its of [SIZE[v.kind].reach, -SIZE[v.kind].reach]) touch(car, mine, v, its);
  }
}

/** `mine`, `its`: where the discs are along each vehicle. */
function touch(car: Car, mine: number, v: Vehicle, its: number) {
  const [sin, cos] = [Math.sin(v.yaw), Math.cos(v.yaw)];
  const dx = v.x + sin * its - (car.x + Math.sin(car.yaw) * mine);
  const dz = v.z + cos * its - (car.z + Math.cos(car.yaw) * mine);
  const distance = Math.hypot(dx, dz) || 0.01;
  const over = RADIUS * 2 - distance;
  if (over <= 0) return;
  const [nx, nz] = [dx / distance, dz / distance]; // from the player to the other
  const { mass } = SIZE[v.kind];

  car.x -= nx * over;
  car.z -= nz * over;
  const closing = (car.vx - sin * v.speed) * nx + (car.vz - cos * v.speed) * nz;
  if (closing <= 0) return;
  const shock = ((1 + BOUNCE) * closing) / (1 + 1 / mass);
  car.vx -= shock * nx;
  car.vz -= shock * nz;
  car.hit = Math.max(car.hit, closing);
  // hit on a corner, a car turns
  const lever = mine * (nx * Math.cos(car.yaw) - nz * Math.sin(car.yaw));
  car.yawRate = clamp(car.yawRate - lever * shock * 0.12, -2.5, 2.5);
  // the other one is slowed or pushed along, and out of its lane
  v.speed = Math.max(0, v.speed + (shock / mass) * (nx * sin + nz * cos));
  const sideways = (nx * cos - nz * sin) * v.way; // to the left of the road
  v.shove = clamp(v.shove + (sideways * shock * 0.12) / mass, -2.2, 2.2);
}
