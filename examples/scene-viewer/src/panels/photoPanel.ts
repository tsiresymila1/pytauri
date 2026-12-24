// Photos: the view as a file, larger than the screen if needed.
import { save } from "pytauri-next/dialog";
import { revealItemInDir } from "pytauri-next/opener";
import * as api from "../client/apiClient";
import { photograph } from "../scene/capture";
import type { Viewer } from "../scene/viewer";
import { byId, sizeOf, status } from "../ui/dom";

export class PhotoPanel {
  private readonly viewer: Viewer;

  constructor(viewer: Viewer) {
    this.viewer = viewer;
    byId("photo-save").onclick = () => this.ask();
  }

  /** Ask where, then take it. */
  async ask() {
    const file = await save({
      defaultPath: "photo.jpg",
      filters: [
        { name: "JPEG photo", extensions: ["jpg"] },
        { name: "PNG photo", extensions: ["png"] },
      ],
    });
    if (!file) return;
    try {
      await revealItemInDir(await this.take(file));
    } catch (e) {
      status(`Photo failed: ${e}`);
    }
  }

  async take(file: string): Promise<string> {
    status("Taking the photo…");
    const type = file.toLowerCase().endsWith(".png") ? "image/png" : "image/jpeg";
    const picture = await photograph(this.viewer, sizeOf("photo-size"), type);
    // a header only takes ASCII
    const out = await api.photoSave(picture, { headers: { "x-path": encodeURIComponent(file) } });
    status("Photo saved.");
    return out;
  }
}
