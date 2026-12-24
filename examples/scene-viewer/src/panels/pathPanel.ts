// The video: viewpoints, play, export.
import { save } from "pytauri-next/dialog";
import { revealItemInDir } from "pytauri-next/opener";
import type { CameraPath } from "../scene/cameraPath";
import { button, byId, h, sizeOf, status } from "../ui/dom";
import { exportVideo } from "../scene/videoExport";
import type { Viewer } from "../scene/viewer";
import { clock } from "./sunPanel";

export class PathPanel {
  private readonly viewer: Viewer;
  private readonly path: CameraPath;
  /** Viewpoints were added or removed. */
  onChange = () => {};

  constructor(viewer: Viewer, path: CameraPath) {
    this.viewer = viewer;
    this.path = path;
    byId("add").onclick = () => {
      path.add();
      this.refresh();
    };
    byId("around").onclick = () => {
      path.turnAround();
      this.refresh();
    };
    byId("play").onclick = () => path.play(this.seconds);
    byId("export").onclick = () => this.askAndExport();
    this.refresh();
  }

  refresh() {
    this.onChange();
    byId("keys").replaceChildren(...this.path.viewpoints.map((_, i) => this.row(i)));
    this.enable(this.path.viewpoints.length >= 2);
  }

  async export(file: string): Promise<string> {
    const bar = byId<HTMLProgressElement>("progress");
    const fps = Number(byId<HTMLSelectElement>("fps").value);
    bar.hidden = false;
    this.enable(false);
    try {
      const video = { path: file, fps, seconds: this.seconds, size: sizeOf("video-size") };
      const out = await exportVideo(this.viewer, this.path, video, (done, total) => {
        bar.value = done / total;
        status(`Frame ${done} / ${total}`);
      });
      status("Video saved.");
      return out;
    } finally {
      bar.hidden = true;
      this.enable(true);
    }
  }

  private async askAndExport() {
    const file = await save({
      defaultPath: "flythrough.mp4",
      filters: [{ name: "MP4 video", extensions: ["mp4"] }],
    });
    if (!file) return;
    try {
      await revealItemInDir(await this.export(file));
    } catch (e) {
      status(`Export failed: ${e}`);
    }
  }

  private get seconds() {
    return Math.max(1, Number(byId<HTMLInputElement>("duration").value) || 8);
  }

  private enable(on: boolean) {
    for (const id of ["play", "export"]) byId<HTMLButtonElement>(id).disabled = !on;
  }

  private row(index: number) {
    const { picture, hour } = this.path.viewpoints[index];
    const go = button("", () => this.path.goTo(index));
    go.append(picture, h("span", {}, `Viewpoint ${index + 1}`, h("small", {}, clock(hour))));
    const remove = button("×", () => {
      this.path.remove(index);
      this.refresh();
    });
    remove.setAttribute("aria-label", `Remove viewpoint ${index + 1}`);
    return h("li", {}, go, remove);
  }
}
