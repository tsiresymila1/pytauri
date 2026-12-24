// What is known of the selected element: measured on its shape, and written in the file.
import { type Element, type OpenScene, readable, type Selection } from "../building";
import * as api from "../client/apiClient";
import { IS_MAC } from "../ui/commands";
import { byId, h } from "../ui/dom";

export class DetailsPanel {
  source = "";
  private asked = 0; // only the answer to the last click is shown

  constructor(selection: Selection) {
    selection.onChange((elements) => void this.show(elements));
  }

  open(scene: OpenScene) {
    this.source = scene.source;
  }

  private async show(elements: Element[]) {
    const turn = ++this.asked;
    const panel = byId("details-content");
    if (elements.length > 1) return panel.replaceChildren(summary(elements));
    const [element] = elements;
    if (!element) {
      const more = `${IS_MAC ? "⌘" : "Ctrl"}-click to add others.`;
      const hint = h("p", { className: "hint" }, `Click an element of the building. ${more}`);
      return panel.replaceChildren(hint);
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

/** Several elements: how many, and how much of them. */
function summary(elements: Element[]) {
  const volumes = elements.map((e) => e.volume ?? null);
  const known = volumes.filter((v) => v !== null);
  const area = elements.reduce((sum, e) => sum + e.area, 0);
  const kinds = new Set(elements.map((e) => readable(e.kind)));
  const all = known.length === volumes.length ? "" : ` (${known.length} closed shapes)`;
  return table(`${elements.length} elements`, {
    Kinds: [...kinds].join(", "),
    Area: `${area.toFixed(2)} m²`,
    Volume: `${known.reduce((sum, v) => sum + v, 0).toFixed(3)} m³${all}`,
  });
}

function table(title: string, values: Record<string, string>) {
  const rows = Object.entries(values).map(([name, value]) =>
    h("tr", {}, h("th", { scope: "row" }, readable(name)), h("td", {}, value)),
  );
  return h("table", { className: "facts" }, h("caption", {}, title), h("tbody", {}, ...rows));
}
