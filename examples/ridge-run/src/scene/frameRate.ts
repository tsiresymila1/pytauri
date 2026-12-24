// Counts the frames, and adapts the resolution to the GPU: lower when frames are late,
// back up when there is margin.
import type { View } from "./view";

const MIN_SCALE = 0.5;
const FIXED = { high: 1, low: 0.6 }; // shares of the full resolution

export type Quality = "auto" | keyof typeof FIXED;

export class FrameRate {
  private readonly view: View;
  private readonly show: (text: string) => void;
  private frames = 0;
  private since = performance.now();
  private quality: Quality = "auto";
  private trend = 0; // seconds in a row: positive too slow, negative with margin

  constructor(view: View, show: (text: string) => void) {
    this.view = view;
    this.show = show;
  }

  /** "auto" follows the GPU, the others do not move. */
  setQuality(quality: Quality) {
    this.quality = quality;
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
    if (fps < 52) this.trend = Math.max(0, this.trend) + 1;
    else if (fps > 57) this.trend = Math.min(0, this.trend) - 1;
    else this.trend = 0;
    // two slow seconds, not one: a single hitch is not a slow GPU
    if (this.trend >= 2) this.setScale(Math.max(MIN_SCALE, this.view.scale - 0.15));
    else if (this.trend <= -10) this.setScale(Math.min(1, this.view.scale + 0.1));
  }

  private setScale(scale: number) {
    this.trend = 0;
    if (scale === this.view.scale) return;
    this.view.scale = scale;
    this.view.fit();
  }
}
