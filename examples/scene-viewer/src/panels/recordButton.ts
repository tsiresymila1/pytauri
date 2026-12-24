// Films what happens in the view, at once, until Stop. The panels are not in the film.
import { LiveRecorder } from "../scene/liveRecorder";
import type { Viewer } from "../scene/viewer";
import { byId, status } from "../ui/dom";
import { showTake } from "../ui/take";

const WIDEST = 1920;

export class RecordButton {
  private readonly viewer: Viewer;
  private readonly recorder: LiveRecorder;
  private readonly pause = byId<HTMLButtonElement>("pause");

  constructor(viewer: Viewer) {
    this.viewer = viewer;
    this.recorder = new LiveRecorder(viewer);
    byId("record").onclick = byId("stop").onclick = () => this.toggle();
    this.pause.onclick = () => {
      this.recorder.pause(!this.recorder.paused);
      this.pause.ariaPressed = String(this.recorder.paused);
      document.body.classList.toggle("paused", this.recorder.paused);
    };
  }

  /** For Escape. */
  get on() {
    return this.recorder.recording;
  }

  set(_: false) {
    void this.toggle();
  }

  async toggle() {
    try {
      if (this.recorder.recording) showTake(await this.stop());
      else await this.start();
    } catch (e) {
      this.show(false);
      status(`Recording failed: ${e}`);
    }
  }

  async start() {
    const time = (s: number) => {
      const seconds = String(Math.floor(s % 60)).padStart(2, "0");
      byId("record-time").textContent = `${Math.floor(s / 60)}:${seconds}`;
    };
    time(0);
    this.show(true);
    await this.recorder.start(WIDEST, time, (e) => {
      this.show(false);
      status(`Recording failed: ${e}`);
    });
  }

  async stop(): Promise<string> {
    try {
      return await this.recorder.stop();
    } finally {
      this.show(false);
    }
  }

  private show(recording: boolean) {
    this.viewer.overlay.visible = !recording;
    this.viewer.redraw();
    this.pause.ariaPressed = "false";
    document.body.classList.remove("paused");
    document.body.classList.toggle("recording", recording);
    byId("recording").hidden = !recording;
    byId("bar").hidden = recording;
  }
}
