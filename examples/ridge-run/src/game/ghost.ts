// The record of a lap: ten poses a second, in a flat list of numbers.
import { blend, type Pose } from "../sim/pose";

const HZ = 10; // same as GHOST_HZ in services/records.py
const SIZE = 4; // x, y, z, yaw

/** Add the pose of the car, when a new sample is due. */
export function record(ghost: number[], time: number, { x, y, z, yaw }: Pose) {
  if (ghost.length / SIZE <= time * HZ) ghost.push(x, y, z, yaw);
}

/** Where the ghost is after `time` seconds; `null` outside the lap. */
export function replay(ghost: number[], time: number): Pose | null {
  const i = Math.floor(time * HZ);
  if (time <= 0 || (i + 2) * SIZE > ghost.length) return null;
  return blend(sample(ghost, i), sample(ghost, i + 1), (time * HZ) % 1);
}

function sample(ghost: number[], i: number): Pose {
  const [x, y, z, yaw] = ghost.slice(i * SIZE, (i + 1) * SIZE);
  return { x, y, z, yaw };
}
