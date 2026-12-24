// The roller: puts the chosen material on what is clicked.
import type { Painting } from "../painting";
import type { Finish } from "../scene/finishes";
import type { Painter } from "../scene/painter";
import type { Picker } from "../scene/picker";
import { isShape } from "../scene/shapes";
import { status } from "../ui/dom";
import type { Tool } from "./tool";

export class PaintTool implements Tool {
  readonly cursor = "cell";
  readonly drag = "turn";
  /** `null`: back to the material of the file. */
  finish: Finish | null = null;
  /** On everything that has the same material, not only this element. */
  everywhere = false;
  private readonly picker: Picker;
  private readonly painter: Painter;
  private readonly painting: Painting;

  constructor(picker: Picker, painter: Painter, painting: Painting) {
    this.picker = picker;
    this.painter = painter;
    this.painting = painting;
  }

  enter() {
    status("Choose a material, then click what it covers.");
  }

  leave() {
    status("");
  }

  click(e: PointerEvent) {
    const hit = this.picker.at(e.clientX, e.clientY);
    if (hit?.object && isShape(hit.object.kind))
      return void this.painting.paintObject(hit.object, this.finish);
    if (hit?.element == null) return status("Only the elements of a building take a material.");
    const part = this.painter.partAt(hit.mesh, hit.element);
    const parts = this.everywhere ? this.painter.everywhere(part.material) : [part];
    this.painting.paint(parts, this.finish);
    const covered = parts.length > 1 ? ` on ${parts.length} elements` : "";
    status(`${this.finish?.name ?? "The material of the file"}${covered}`);
  }
}
