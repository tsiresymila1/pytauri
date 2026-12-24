// What is known of the selected element: measured on its shape, and written in the file.
import { type Element, type OpenScene, readable, type Selection } from "../building";
import * as api from "../client/apiClient";
import { byId, h } from "../ui/dom";

export class DetailsPanel {
  source = "";
  private asked = 0; // only the answer to the last click is shown

  constructor(selection: Selection) {
    selection.onChange((element) => void this.show(element));
  }

  open(scene: OpenScene) {
    this.source = scene.source;
  }

  private async show(element: Element | null) {
    const turn = ++this.asked;
    const panel = byId("details-content");
    if (!element) {
      panel.replaceChildren(h("p", { className: "hint" }, "Click an element of the building."));
      return;
    }
    const measured = {
      Storey: element.storey,
      Material: element.material,
      Area: `${element.area.toFixed(2)} m²`,
      Volume:
        element.volume == null ? "The shape is not closed" : `${element.volume.toFixed(3)} m³`,
    };
    const head = [h("h2", {}, element.name), table("Measured on the shape", measured)];
    panel.replaceChildren(...head);
    try {
      const groups = await api.elementProperties({ source: this.source, guid: element.guid });
      if (turn !== this.asked) return;
      panel.replaceChildren(...head, ...groups.map(({ name, values }) => table(name, values)));
    } catch (e) {
      if (turn === this.asked) panel.append(h("p", { className: "hint" }, String(e)));
    }
  }
}

function table(title: string, values: Record<string, string>) {
  const rows = Object.entries(values).map(([name, value]) =>
    h("tr", {}, h("th", { scope: "row" }, readable(name)), h("td", {}, value)),
  );
  return h("table", { className: "facts" }, h("caption", {}, title), h("tbody", {}, ...rows));
}
