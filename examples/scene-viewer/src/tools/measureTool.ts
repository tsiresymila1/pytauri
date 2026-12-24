// Distances, two clicks each.
import type { Measures } from "../scene/measure";
import type { Picker } from "../scene/picker";
import { status } from "../ui/dom";
import type { Tool } from "./tool";

export class MeasureTool implements Tool {
  readonly cursor = "crosshair";
  readonly drag = "turn";
  private readonly picker: Picker;
  private readonly measures: Measures;

  constructor(picker: Picker, measures: Measures) {
    this.picker = picker;
    this.measures = measures;
  }

  enter() {
    status("Click two points. Corners attract the pointer.");
  }

  leave() {
    this.measures.clear();
    status("");
  }

  click(e: PointerEvent) {
    const hit = this.picker.at(e.clientX, e.clientY);
    if (!hit) return;
    const distance = this.measures.add(hit.point);
    this.measures.draw();
    if (distance !== null) status(`${distance.toFixed(3)} m`);
  }
}
