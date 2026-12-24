// The presentation board: draws each sheet, and lets Python bind them in a PDF.
import { save } from "pytauri-next/dialog";
import { revealItemInDir } from "pytauri-next/opener";
import type { Building } from "../building";
import * as api from "../client/apiClient";
import { drawAll } from "../scene/drawings";
import type { Viewer } from "../scene/viewer";
import { byId, status } from "../ui/dom";

export class BoardButton {
  private readonly viewer: Viewer;
  private readonly building: () => Building | null;

  constructor(viewer: Viewer, building: () => Building | null) {
    this.viewer = viewer;
    this.building = building;
    byId("board").onclick = () => this.ask();
  }

  async ask() {
    const defaultPath = `${byId("title").textContent}.pdf`;
    const path = await save({ defaultPath, filters: [{ name: "PDF", extensions: ["pdf"] }] });
    if (!path) return;
    try {
      const made = await this.make(path);
      status("The board is saved.");
      await revealItemInDir(made);
    } catch (e) {
      status(`The board was not made: ${e}`);
    }
  }

  async make(path: string): Promise<string> {
    const building = this.building();
    this.viewer.drive(null);
    await api.boardBegin();
    await drawAll(this.viewer, building, async (sheet, picture) => {
      status(`Drawing: ${sheet.title}`);
      const said = encodeURIComponent(JSON.stringify(sheet)); // a header only takes ASCII
      await api.boardAdd(picture, { headers: { "x-drawing": said } });
    });
    return api.boardSave({ path, name: byId("title").textContent!, building });
  }
}
