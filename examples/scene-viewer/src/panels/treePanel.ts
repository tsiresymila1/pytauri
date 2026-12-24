// The building as a tree: storeys, kinds of elements, elements. Boxes hide, names select.
import { type Building, type Element, readable, type Selection } from "../building";
import type { Visibility } from "../visibility";
import { byId, h } from "../ui/dom";

const PLURALS: Record<string, string> = {
  Covering: "Coverings and floors",
  BuildingElementProxy: "Other elements",
  FurnishingElement: "Furniture",
  ColumnSegment: "Columns",
};

export class TreePanel {
  private readonly visibility: Visibility;
  private readonly selection: Selection;
  private readonly rows = new Map<number, HTMLButtonElement>();
  private readonly boxes = new Map<HTMLInputElement, number[]>();

  constructor(visibility: Visibility, selection: Selection) {
    this.visibility = visibility;
    this.selection = selection;
    selection.onChange((elements) => this.mark(elements));
    visibility.onChange(() => this.tick());
  }

  show(building: Building | null) {
    this.rows.clear();
    this.boxes.clear();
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
    const ids = elements.map((e) => e.id);
    this.boxes.set(box, ids);
    box.onchange = () => this.visibility.show(ids, box.checked);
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
    name.onclick = (e) =>
      e.metaKey || e.ctrlKey || e.shiftKey
        ? this.selection.toggle(element.id)
        : this.selection.set([element.id]);
    this.rows.set(element.id, name);
    return h("li", {}, name);
  }

  /** A box is half ticked when some of its elements are hidden. */
  private tick() {
    const { hidden } = this.visibility;
    for (const [box, ids] of this.boxes) {
      const gone = ids.filter((id) => hidden.has(id)).length;
      box.checked = gone < ids.length;
      box.indeterminate = gone > 0 && gone < ids.length;
    }
    for (const [id, row] of this.rows) row.classList.toggle("hidden", hidden.has(id));
  }

  private mark(elements: Element[]) {
    const ids = new Set(elements.map((e) => e.id));
    for (const [id, row] of this.rows) row.classList.toggle("selected", ids.has(id));
    if (elements.length !== 1) return;
    const row = this.rows.get(elements[0].id);
    for (let p = row?.closest("details"); p; p = p.parentElement?.closest("details")) p.open = true;
    row?.scrollIntoView({ block: "nearest" });
  }
}
