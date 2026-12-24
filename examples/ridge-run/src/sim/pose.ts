// Where a car is. The physics and the ghost both move by steps: blend two of them.
export type Pose = { x: number; y: number; z: number; yaw: number };

const mix = (a: number, b: number, t: number) => a + (b - a) * t;

/** `t` in [0, 1] from `a` to `b`. The yaw is never wrapped, so it blends like the rest. */
export function blend(a: Pose, b: Pose, t: number): Pose {
  return {
    x: mix(a.x, b.x, t),
    y: mix(a.y, b.y, t),
    z: mix(a.z, b.z, t),
    yaw: mix(a.yaw, b.yaw, t),
  };
}
