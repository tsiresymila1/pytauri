// The wheel under the left thumb: slide to the side to turn it, let go to straighten.
const TRAVEL = 74; // pixels of the thumb, from straight to full lock
const LOCK = 115; // degrees of the picture
const FINE = 1.35; // above 1: precise around the middle

export class SteeringWheel {
  /** -1 to 1, positive to the left. */
  value = 0;
  private readonly rim: SVGElement;
  private finger: { id: number; x: number } | null = null;

  constructor(area: HTMLElement) {
    this.rim = area.querySelector("svg")!;
    area.addEventListener("pointerdown", (e) => {
      if (this.finger) return;
      e.preventDefault();
      area.setPointerCapture(e.pointerId);
      this.finger = { id: e.pointerId, x: e.clientX };
      area.classList.add("on");
    });
    area.addEventListener("pointermove", (e) => {
      if (e.pointerId === this.finger?.id) this.turn((e.clientX - this.finger.x) / TRAVEL);
    });
    for (const end of ["pointerup", "pointercancel"] as const)
      area.addEventListener(end, (e) => {
        if (e.pointerId !== this.finger?.id) return;
        area.classList.remove("on");
        this.release();
      });
  }

  release() {
    this.finger = null;
    this.turn(0);
  }

  private turn(right: number) {
    const share = Math.max(-1, Math.min(1, right));
    this.value = -Math.sign(share) * Math.abs(share) ** FINE;
    this.rim.style.transform = `rotate(${share * LOCK}deg)`;
  }
}
