// The phone itself is the wheel.
const FULL = 0.5; // radians, about 30 degrees: full lock
const STILL = 0.04; // nobody holds a phone perfectly level

/** How far a phone held sideways is turned, -1 to 1, positive to the left. `angle`: of its screen. */
export function steerOf({ x, y, z }: { x: number; y: number; z: number }, angle: number) {
  const turned = Math.atan2(y, Math.hypot(x, z)) * (angle === 270 ? 1 : -1);
  const beyond = Math.max(0, Math.abs(turned) - STILL) / (FULL - STILL);
  return Math.sign(turned) * Math.min(1, beyond);
}

export class Tilt {
  value = 0;

  enable(on: boolean) {
    this.value = 0;
    if (on) addEventListener("devicemotion", this.follow);
    else removeEventListener("devicemotion", this.follow);
  }

  private readonly follow = ({ accelerationIncludingGravity: g }: DeviceMotionEvent) => {
    if (g?.x == null || g.y == null || g.z == null) return;
    this.value = steerOf({ x: g.x, y: g.y, z: g.z }, screen.orientation.angle);
  };
}
