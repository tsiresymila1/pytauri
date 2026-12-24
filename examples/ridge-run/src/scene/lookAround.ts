// The player turns the camera: by dragging the mouse, with two keys, or the right stick.
// It comes back by itself, a moment after the last movement.
const SPEED = 0.0042; // radians for one pixel
const [UP, DOWN] = [0.7, 0.75]; // radians
const PATIENCE = 1.8; // seconds before it comes back
const RETURN = 3.5; // how fast

export class LookAround {
  /** Radians: positive to the left, positive up. */
  yaw = 0;
  pitch = 0;
  enabled = true;
  private held = { yaw: 0, active: false }; // by the keys or the stick
  private rest = 0; // seconds since the last movement
  private dragging = false;

  constructor(canvas: HTMLElement) {
    canvas.addEventListener("pointerdown", (e) => {
      if (!this.enabled) return;
      this.dragging = true;
      canvas.setPointerCapture(e.pointerId);
    });
    canvas.addEventListener("pointermove", (e) => {
      if (!this.dragging || !this.enabled) return;
      this.rest = 0;
      this.yaw = wrap(this.yaw - e.movementX * SPEED);
      this.pitch = Math.max(-DOWN, Math.min(UP, this.pitch - e.movementY * SPEED));
    });
    for (const end of ["pointerup", "pointercancel"])
      canvas.addEventListener(end, () => (this.dragging = false));
  }

  /** Look there as long as it is asked: 1 is straight to the left, `Math.PI` behind. */
  hold(yaw: number | null) {
    this.held = { yaw: yaw ?? 0, active: yaw !== null };
  }

  reset() {
    this.yaw = this.pitch = 0;
  }

  update(dt: number) {
    const ease = (to: number, speed: number) => (1 - Math.exp(-speed * dt)) * wrap(to - this.yaw);
    if (this.held.active) {
      this.rest = PATIENCE;
      this.yaw = wrap(this.yaw + ease(this.held.yaw, 12));
      return;
    }
    if (this.dragging) return;
    this.rest += dt;
    if (this.rest < PATIENCE) return;
    this.yaw = wrap(this.yaw + ease(0, RETURN));
    this.pitch *= Math.exp(-RETURN * dt);
  }
}

const wrap = (angle: number) => Math.atan2(Math.sin(angle), Math.cos(angle));
