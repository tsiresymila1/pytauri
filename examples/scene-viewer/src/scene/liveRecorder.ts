// Films the view while it is used: what is on the screen, without the panels.
import * as api from "../client/apiClient";
import { encode } from "./capture";
import type { Viewer } from "./viewer";

const FPS = 30;
const even = (n: number) => 2 * Math.round(n / 2); // H.264 wants it

export class LiveRecorder {
  private readonly viewer: Viewer;
  private readonly copy = document.createElement("canvas");
  private filming: Promise<void> | null = null;
  private end = Infinity; // when it was stopped, on the clock of the page
  private pausedAt = 0; // 0: it is not paused
  private lost = 0; // milliseconds of pause

  constructor(viewer: Viewer) {
    this.viewer = viewer;
    viewer.onDraw.push(() => this.filming && this.grab());
  }

  get recording() {
    return this.filming !== null;
  }

  get paused() {
    return this.pausedAt > 0;
  }

  /** What happens until it goes on is not in the film. */
  pause(on: boolean) {
    if (on === this.paused) return;
    if (!on) this.lost += performance.now() - this.pausedAt;
    this.pausedAt = on ? performance.now() : 0;
  }

  /** `widest`: in pixels. `onTime` gets the seconds of film. `onStop` is called if it stops by itself. */
  async start(
    path: string,
    widest: number,
    onTime: (seconds: number) => void,
    onStop: (error: unknown) => void,
  ) {
    const { width, height } = this.viewer.canvas;
    const scale = Math.min(1, widest / width);
    Object.assign(this.copy, { width: even(width * scale), height: even(height * scale) });
    await api.exportBegin({ path, fps: FPS });
    this.end = Infinity;
    this.pausedAt = this.lost = 0;
    this.viewer.redraw(); // a still view must be drawn once to be filmed
    this.filming = this.film(onTime);
    this.filming.catch((error) => {
      this.filming = null;
      onStop(error);
    });
  }

  /** Returns the path of the film. */
  async stop(): Promise<string> {
    this.pause(false);
    this.end = performance.now();
    await this.filming;
    this.filming = null;
    return api.exportFinish();
  }

  /**
   * The film keeps the time of the clock: when a picture took too long, it is there several
   * times, as a slow screen would show it.
   */
  private async film(onTime: (seconds: number) => void) {
    const start = performance.now();
    const now = () => {
      const time = Math.min(performance.now(), this.end, this.pausedAt || Infinity);
      return (time - start - this.lost) / 1000;
    };
    let written = 0;
    // one more turn after the end: the last picture stays until then
    for (let last = false; !last;) {
      last = this.end < Infinity;
      if (this.paused) {
        await new Promise((ok) => setTimeout(ok, 50));
        continue;
      }
      const picture = await encode(this.copy);
      const due = Math.max(written + 1, Math.floor(now() * FPS));
      for (; written < due; written++) await api.exportFrame(picture);
      onTime(written / FPS);
      const early = written / FPS - now();
      if (early > 0) await new Promise((ok) => setTimeout(ok, early * 1000));
    }
  }

  /** Right after a frame is drawn: later, WebGPU has cleared it. */
  private grab() {
    const { width, height } = this.copy;
    const { canvas } = this.viewer;
    const scale = Math.min(width / canvas.width, height / canvas.height);
    const [w, h] = [canvas.width * scale, canvas.height * scale];
    const context = this.copy.getContext("2d")!;
    context.fillRect(0, 0, width, height); // black bars, if the window changed its shape
    context.drawImage(canvas, (width - w) / 2, (height - h) / 2, w, h);
  }
}
