// Giving other materials to the building and to simple shapes. It can be undone.
import type { History } from "./history";
import type { Finish } from "./scene/finishes";
import type { Objects } from "./scene/objects";
import type { Placed } from "./scene/placed";
import type { Painter, Part } from "./scene/painter";
import { isShape, withFinish } from "./scene/shapes";

export class Painting {
  private readonly history: History;
  private readonly painter: Painter;
  private readonly objects: Objects;

  constructor(history: History, painter: Painter, objects: Objects) {
    this.history = history;
    this.painter = painter;
    this.objects = objects;
  }

  /** `null`: as in the file. */
  paint(parts: Part[], finish: Finish | null) {
    const before = this.painter.all;
    const after = this.painter.with(parts, finish);
    this.history.do({
      apply: () => this.painter.set(after),
      revert: () => this.painter.set(before),
    });
  }

  /** Simple shapes take a finish too. */
  async paintObject(object: Placed, finish: Finish | null) {
    if (!isShape(object.kind)) return;
    const [before, after] = [object.kind, withFinish(object.kind, finish?.id ?? "plaster")];
    await this.objects.prepare(after);
    const set = (kind: string) => {
      object.kind = kind;
      this.objects.update();
    };
    this.history.do({ apply: () => set(after), revert: () => set(before) });
  }
}
