// Keeps the view fluid. While it moves, a computer that cannot follow draws fewer pixels:
// nobody sees it in a moving picture. Once still, all of them are back.
const SCALES = [1, 0.75, 0.6, 0.5, 0.4];
const SLOW = 1 / 52; // seconds between two pictures: more than this is felt
const HITCH = 0.1; // seconds: something else took this time, once
const PATIENCE = { down: 2, up: 30, most: 900 }; // pictures in a row, before changing

export class Pace {
  private level = 0;
  private slow = 0;
  private quick = 0;
  /** Before trying more pixels. Longer after each try that failed. */
  private wait = PATIENCE.up;

  /** What to draw now, of the full size. `seconds`: that the last picture took, if known. */
  moving(seconds: number | null): number {
    if (seconds === null || seconds >= HITCH) return SCALES[this.level];
    const slow = seconds > SLOW;
    this.slow = slow ? this.slow + 1 : 0;
    this.quick = slow ? 0 : this.quick + 1;
    if (this.slow >= PATIENCE.down) {
      this.wait = Math.min(PATIENCE.most, this.wait * 2);
      this.go(seconds > 2 * SLOW ? 2 : 1);
    } else if (this.quick >= this.wait) this.go(-1);
    return SCALES[this.level];
  }

  private go(step: number) {
    this.level = Math.min(SCALES.length - 1, Math.max(0, this.level + step));
    this.slow = this.quick = 0;
  }
}
