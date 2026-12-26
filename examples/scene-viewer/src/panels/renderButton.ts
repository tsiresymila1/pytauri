// A realistic picture of the view, made by Blender while one goes on working.
import { enlarge } from "../chat/lightbox";
import * as api from "../client/apiClient";
import type { Objects } from "../scene/objects";
import { realScene } from "../scene/realScene";
import type { Viewer } from "../scene/viewer";
import { byId, sizeOf, status } from "../ui/dom";

const SAMPLES = 128;
const AGAIN = 1000; // milliseconds between two looks at how far it is

export class RenderButton {
  private readonly viewer: Viewer;
  private readonly objects: Objects;
  private readonly button = byId<HTMLButtonElement>("render");
  private busy = false;

  constructor(viewer: Viewer, objects: Objects) {
    this.viewer = viewer;
    this.objects = objects;
    this.button.onclick = () => void this.toggle();
  }

  /** Make one, or stop the one that is being made. */
  async toggle() {
    if (this.busy) return api.realisticStop();
    try {
      const picture = await this.make(sizeOf("photo-size"));
      status("");
      enlarge([picture], 0);
    } catch (e) {
      status(String(e) === "stopped" ? "" : `No realistic picture: ${e}`);
    }
  }

  /** Returns a data: URL. */
  async make(size: { width: number; height: number }, samples = SAMPLES): Promise<string> {
    if (this.busy) throw new Error("Blender is already making a picture");
    this.show(true);
    status("Giving the scene to Blender…");
    const looking = setInterval(async () => {
      const done = await api.realisticDone().catch(() => 0);
      if (this.busy && done) status(`Blender makes the picture: ${Math.round(done * 100)} %`);
    }, AGAIN);
    try {
      const { lamps } = this.objects;
      const scene = await realScene(this.viewer, lamps, size, samples);
      return await api.realisticPicture(scene as never);
    } finally {
      clearInterval(looking);
      this.show(false);
    }
  }

  private show(busy: boolean) {
    this.busy = busy;
    this.button.classList.toggle("busy", busy);
    this.button.lastChild!.textContent = busy ? "Stop" : "Render";
  }
}
