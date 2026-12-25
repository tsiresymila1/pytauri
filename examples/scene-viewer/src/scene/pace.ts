// Keeps the view fluid. While it moves, a computer that cannot follow draws fewer pixels:
// nobody sees it in a moving picture. Once still, all of them are back.
const SCALES = [1, 0.75, 0.6, 0.5, 0.4];
const GOOD = 1 / 60; // seconds between two pictures
const SLOW = 1 / 53; // on average: one late picture is not a slow computer
const EASY = 1.8e6; // pixels that any computer can follow
const HITCH = 0.1; // seconds: something else took this time, once
const NEW = 0.15; // the part of the last picture in the average
const AFTER = 6; // pictures after a start or a change: they pay for it, and say nothing
const WAIT = { least: 40, most: 900 }; // good pictures before trying more pixels

export class Pace {
  private level = 0;
  private average = GOOD;
  private good = 0;
  private ignored = AFTER;
  /** Longer after each try that failed. */
  private wait = WAIT.least;
  private steady = false;

  /** What to draw now, of the full size. `seconds`: that the last picture took, if known. */
  moving(seconds: number | null): number {
    if (seconds === null) this.ignored = AFTER;
    else if (this.ignored > 0) this.ignored--;
    else if (seconds < HITCH) this.judge(seconds);
    return SCALES[this.level];
  }

  /** A long movement begins, in a view of so many pixels: few of them from the start, and no
   * try to have more on the way, which would be seen. `null`: it is over. */
  hold(pixels: number | null) {
    this.steady = pixels !== null;
    if (pixels === null) return;
    const enough = SCALES.findIndex((scale) => scale * scale * pixels <= EASY);
    this.go((enough < 0 ? SCALES.length - 1 : enough) - this.level);
  }

  private judge(seconds: number) {
    this.average += (seconds - this.average) * NEW;
    this.good++;
    if (this.average > SLOW) {
      this.wait = Math.min(WAIT.most, this.wait * 2);
      this.go(1);
    } else if (!this.steady && this.good >= this.wait && this.level > 0) this.go(-1);
  }

  private go(step: number) {
    this.level = Math.min(SCALES.length - 1, Math.max(0, this.level + step));
    this.average = GOOD;
    this.good = 0;
    this.ignored = AFTER;
  }
}
