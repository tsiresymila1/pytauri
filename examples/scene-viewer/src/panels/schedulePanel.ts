// The schedule: how much of each thing, and the rooms. Computed and written by Python.
import { save } from "pytauri-next/dialog";
import { revealItemInDir } from "pytauri-next/opener";
import { type Building, readable } from "../building";
import * as api from "../client/apiClient";
import { byId, h, status } from "../ui/dom";

export class SchedulePanel {
  private building: Building | null = null;

  constructor() {
    byId("schedule-export").onclick = () => this.export();
  }

  async show(building: Building | null) {
    this.building = building;
    byId<HTMLButtonElement>("schedule-export").disabled = !building;
    const content = byId("schedule-content");
    if (!building) {
      content.replaceChildren(
        h("p", { className: "hint" }, "Only buildings (IFC or Datasmith files) have a schedule."),
      );
      return;
    }
    const rows = await api.scheduleCompute(building.elements);
    if (this.building !== building) return;
    const total = building.rooms.reduce((sum, room) => sum + room.area, 0);
    content.replaceChildren(
      h(
        "p",
        { className: "hint" },
        "Measured on the shapes. Walls: their largest side, without the openings.",
      ),
      table(
        ["Element", "No.", "Area m²", "Vol. m³"],
        rows.map((r) => [
          `${readable(r.kind)}, ${r.material}`,
          r.count,
          r.area.toFixed(1),
          r.volume?.toFixed(2) ?? "–",
        ]),
      ),
      table(
        ["Room", "Storey", "Area m²"],
        building.rooms.map((r) => [r.name, r.storey, r.area.toFixed(1)]),
        ["Total", "", total.toFixed(1)],
      ),
    );
  }

  private async export() {
    const { building } = this;
    if (!building) return;
    const path = await save({
      defaultPath: "schedule.csv",
      filters: [{ name: "CSV", extensions: ["csv"] }],
    });
    if (!path) return;
    try {
      await revealItemInDir(await api.scheduleExport({ building, path }));
      status("Schedule saved.");
    } catch (e) {
      status(String(e));
    }
  }
}

type Cell = string | number;

function table(heads: string[], rows: Cell[][], foot?: Cell[]) {
  const line = (cells: Cell[]) => h("tr", {}, ...cells.map((cell) => h("td", {}, String(cell))));
  const parts = [
    h("thead", {}, h("tr", {}, ...heads.map((head) => h("th", { scope: "col" }, head)))),
    h("tbody", {}, ...rows.map(line)),
  ];
  return h(
    "table",
    { className: "figures" },
    ...parts,
    ...(foot ? [h("tfoot", {}, line(foot))] : []),
  );
}
