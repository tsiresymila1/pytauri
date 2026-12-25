// Counts the frames, and adapts the resolution to the GPU: lower when frames are late,
// back up when there is margin.
import { BUDGET } from "./budget";
import type { View } from "./view";

const [SLOW, FAST] = [54, 58]; // frames per second
const FIXED = { high: 1.5, low: 0.7 }; // of the usual resolution

export type Quality = "auto" | keyof typeof FIXED;

export class FrameRate {
  private readonly view: View;
  private readonly show: (text: string) => void;
  private frames = 0;
  private since = performance.now();
  private quality: Quality = "auto";
  private ceiling = FIXED.high; // the sharpest that is worth trying
  private trend = 0; // seconds in a row: positive too slow, negative with margin

  constructor(view: View, show: (text: string) => void) {
    this.view = view;
    this.show = show;
  }

  /** "auto" follows the GPU, the others do not move. */
  setQuality(quality: Quality) {
    this.quality = quality;
    this.ceiling = FIXED.high;
    this.setScale(quality === "auto" ? 1 : FIXED[quality]);
  }

  tick(now: number) {
    this.frames++;
    if (now - this.since < 1000) return;
    const fps = (this.frames * 1000) / (now - this.since);
    this.frames = 0;
    this.since = now;
    this.show(
      `${Math.round(fps)} fps, ${this.view.backend}, ${Math.round(this.view.scale * 100)}%`,
    );
    if (!document.hidden && this.quality === "auto") this.adapt(fps);
  }

  private adapt(fps: number) {
    this.trend =
      fps < SLOW ? Math.max(0, this.trend) + 1 : fps > FAST ? Math.min(0, this.trend) - 1 : 0;
    const { scale } = this.view;
    // straight to what the GPU can do, but not for a single hitch
    if (this.trend >= 2) this.slower(fps);
    else if (this.trend <= -8) this.setScale(Math.min(this.ceiling, scale + 0.1));
  }

  private slower(fps: number) {
    const { scale } = this.view;
    // do not come back to what was too much, or the picture would keep changing
    this.ceiling = Math.max(1, scale - 0.1);
    this.setScale(Math.max(BUDGET.minScale, scale * Math.max(0.7, Math.sqrt(fps / 60))));
  }

  private setScale(scale: number) {
    this.trend = 0;
    if (scale === this.view.scale) return;
    this.view.scale = scale;
    this.view.fit();
  }
}
