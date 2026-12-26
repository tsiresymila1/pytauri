// The schedule: what to check, how much of each thing, and the rooms. Computed and written by Python.
import { save } from "pytauri-next/dialog";
import { revealItemInDir } from "pytauri-next/opener";
import { type Building, type Issue, readable } from "../building";
import * as api from "../client/apiClient";
import { button, byId, h, status } from "../ui/dom";

export class SchedulePanel {
  private building: Building | null = null;

  /** Look at one of the things to check. */
  onIssue = (_: Issue) => {};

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
    const total = building.rooms.reduce((sum, room) => sum + (room.outside ? 0 : room.area), 0);
    content.replaceChildren(
      ...this.checks(building.issues ?? []),
      h("h2", {}, "Quantities"),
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
        ["Room", "Storey", "Area m²", "Size m"],
        building.rooms.map((r) => [
          r.outside ? `${r.name} (outside)` : r.name,
          r.storey,
          r.area.toFixed(1),
          r.length ? `${r.length.toFixed(2)} × ${r.width!.toFixed(2)}` : "–",
        ]),
        ["Total inside", "", total.toFixed(1), ""],
      ),
      ...(building.rooms.some((r) => r.measured)
        ? [
            h(
              "p",
              { className: "hint" },
              "The file does not list its rooms: they were measured between the walls.",
            ),
          ]
        : []),
    );
  }

  private checks(issues: Issue[]) {
    const problems = [...new Set(issues.map((i) => i.problem))];
    return [
      h("h2", {}, issues.length ? `To check: ${issues.length}` : "Nothing to check was found"),
      ...(issues.length
        ? [h("p", { className: "hint" }, "Click one to see it. No building code is applied.")]
        : []),
      ...problems.map((problem) => {
        const same = issues.filter((i) => i.problem === problem);
        return h(
          "details",
          { className: "checks" },
          h("summary", {}, `${problem} (${same.length})`),
          ...same.map((i) => button(`${i.storey}, ${i.what}`, () => this.onIssue(i))),
        );
      }),
    ];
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
