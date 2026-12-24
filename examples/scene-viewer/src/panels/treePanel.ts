// The building as a tree: storeys, kinds of elements, elements. Boxes hide, names select.
import { type Building, type Element, readable, type Selection } from "../building";
import type { Viewer } from "../scene/viewer";
import { byId, h } from "../ui/dom";

const PLURALS: Record<string, string> = {
  Covering: "Coverings and floors",
  BuildingElementProxy: "Other elements",
  FurnishingElement: "Furniture",
  ColumnSegment: "Columns",
};

export class TreePanel {
  private readonly viewer: Viewer;
  private readonly selection: Selection;
  private readonly rows = new Map<number, HTMLButtonElement>();

  constructor(viewer: Viewer, selection: Selection) {
    this.viewer = viewer;
    this.selection = selection;
    selection.onChange((element) => this.mark(element));
  }

  show(building: Building | null) {
    this.rows.clear();
    const tree = byId("tree");
    if (!building) {
      tree.replaceChildren(
        h(
          "p",
          { className: "hint" },
          "Open an IFC or a Datasmith file to see its storeys and its elements.",
        ),
      );
      return;
    }
    const names = building.storeys.map((s) => s.name).reverse(); // the highest first
    const elsewhere = building.elements.some((e) => !names.includes(e.storey)) ? ["Elsewhere"] : [];
    tree.replaceChildren(
      ...[...names, ...elsewhere].map((name) => {
        const elements = building.elements.filter((e) =>
          name === "Elsewhere" ? !names.includes(e.storey) : e.storey === name,
        );
        return this.branch(name, elements, true, this.kinds(elements));
      }),
    );
  }

  private kinds(elements: Element[]) {
    const kinds = [...new Set(elements.map((e) => e.kind))].sort();
    return kinds.map((kind) => {
      const same = elements.filter((e) => e.kind === kind);
      const leaves = same.map((e) => this.leaf(e));
      return this.branch(PLURALS[kind] ?? `${readable(kind)}s`, same, false, [
        h("ul", {}, ...leaves),
      ]);
    });
  }

  private branch(name: string, elements: Element[], open: boolean, children: Node[]) {
    const box = h("input", { type: "checkbox", checked: true });
    box.setAttribute("aria-label", `Show ${name}`);
    box.onchange = () => {
      this.viewer.states.show(
        elements.map((e) => e.id),
        box.checked,
      );
      for (const inner of branch.querySelectorAll("input")) inner.checked = box.checked;
      this.viewer.redrawAll();
    };
    const count = h("span", { className: "count" }, String(elements.length));
    const branch = h(
      "details",
      { open },
      h("summary", {}, box, h("span", {}, name), count),
      ...children,
    );
    return branch;
  }

  private leaf(element: Element) {
    const name = h("button", { type: "button", textContent: element.name });
    name.onclick = () => this.selection.set(element.id);
    this.rows.set(element.id, name);
    return h("li", {}, name);
  }

  private mark(element: Element | null) {
    for (const [id, row] of this.rows) row.classList.toggle("selected", id === element?.id);
    if (!element) return;
    const row = this.rows.get(element.id);
    for (let p = row?.closest("details"); p; p = p.parentElement?.closest("details")) p.open = true;
    row?.scrollIntoView({ block: "nearest" });
  }
}
