// Film what happens in the view, until the button is pressed again.
import { save } from "pytauri-next/dialog";
import { revealItemInDir } from "pytauri-next/opener";
import { LiveRecorder } from "../scene/liveRecorder";
import type { Viewer } from "../scene/viewer";
import { byId, status } from "../ui/dom";

export class RecordButton {
  private readonly recorder: LiveRecorder;
  private readonly button = byId<HTMLButtonElement>("record");

  constructor(viewer: Viewer) {
    this.recorder = new LiveRecorder(viewer);
    this.button.onclick = () => this.toggle();
  }

  async toggle() {
    try {
      if (this.recorder.recording) return await revealItemInDir(await this.stop());
      const file = await save({
        defaultPath: "visit.mp4",
        filters: [{ name: "MP4 video", extensions: ["mp4"] }],
      });
      if (file) await this.start(file);
    } catch (e) {
      this.failed(e);
    }
  }

  async start(file: string) {
    const time = (s: number) =>
      this.show(`Stop ${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, "0")}`);
    await this.recorder.start(file, time, (e) => this.failed(e));
    this.button.ariaPressed = "true";
    this.lock(true);
  }

  async stop(): Promise<string> {
    try {
      const file = await this.recorder.stop();
      status("Video saved.");
      return file;
    } finally {
      this.reset();
    }
  }

  private failed(error: unknown) {
    this.reset();
    status(`Recording failed: ${error}`);
  }

  private reset() {
    this.button.ariaPressed = "false";
    this.show("Record");
    this.lock(false);
  }

  /** One video at a time; a photo would change the size of the film. */
  private lock(on: boolean) {
    byId("video").inert = on;
    byId<HTMLButtonElement>("photo").disabled = on;
  }

  private show(text: string) {
    this.button.textContent = text;
  }
}
