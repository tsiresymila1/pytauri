// The library of materials. Choosing one takes the roller.
import { type Finish, FINISHES, paintOf } from "../scene/finishes";
import type { PaintTool } from "../tools/paintTool";
import { byId, h } from "../ui/dom";

const COLORS = ["#ffffff", "#e9e2d3", "#c9b79c", "#8c9a86", "#5f7f95", "#b5573c", "#3b3f44"];

export class MaterialsPanel {
  private readonly tool: PaintTool;
  private readonly take: () => void;
  private readonly swatches = new Map<string, HTMLButtonElement>();

  /** `take`: put the roller in the hand. */
  constructor(tool: PaintTool, take: () => void) {
    this.tool = tool;
    this.take = take;
    byId("finishes").replaceChildren(...FINISHES.map((finish) => this.swatch(finish)));
    byId("paints").replaceChildren(...COLORS.map((color) => this.swatch(paintOf(color))));
    const picker = byId<HTMLInputElement>("paint-color");
    picker.oninput = () => this.choose(paintOf(picker.value));
    byId("original").onclick = () => this.choose(null);
    const everywhere = byId<HTMLInputElement>("everywhere");
    everywhere.onchange = () => (tool.everywhere = everywhere.checked);
  }

  /** The tool changed: nothing is chosen without the roller. */
  show(painting: boolean) {
    const id = painting ? (this.tool.finish?.id ?? "") : null;
    for (const [own, swatch] of this.swatches) swatch.ariaPressed = String(own === id);
    byId("original").ariaPressed = String(id === "");
  }

  private choose(finish: Finish | null) {
    this.tool.finish = finish;
    this.take();
    this.show(true);
  }

  private swatch(finish: Finish) {
    const { id, name, picture, color } = finish;
    const sample = h("span", { className: "sample" });
    sample.style.background = picture ? `center / 180% url("${picture}")` : color!;
    const label = id.startsWith("paint") ? [] : [h("span", {}, name)];
    const swatch = h("button", { type: "button", title: name }, sample, ...label);
    swatch.ariaLabel = name;
    swatch.onclick = () => this.choose(finish);
    this.swatches.set(id, swatch);
    return swatch;
  }
}
