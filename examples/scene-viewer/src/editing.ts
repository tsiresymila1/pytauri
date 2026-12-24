// What the user changes around the building. Everything can be undone.
import * as THREE from "three/webgpu";
import { History } from "./history";
import type { Finish } from "./scene/finishes";
import type { Objects, Placed } from "./scene/objects";
import type { Painter, Part } from "./scene/painter";

type Place = Pick<Placed, "position" | "turn" | "size">;

export const placeOf = ({ position, turn, size }: Placed): Place => ({
  position: position.clone(),
  turn,
  size,
});

export class Editing {
  readonly history = new History();
  private readonly objects: Objects;
  private readonly painter: Painter;
  private readonly listeners: ((object: Placed | null) => void)[] = [];
  private chosen: Placed | null = null;

  constructor(objects: Objects, painter: Painter) {
    this.objects = objects;
    this.painter = painter;
  }

  /** The object that is selected. */
  get object() {
    return this.chosen;
  }

  choose(object: Placed | null) {
    this.chosen = object;
    this.objects.mark(object);
    for (const listener of this.listeners) listener(object);
  }

  onChoose(listener: (object: Placed | null) => void) {
    this.listeners.push(listener);
  }

  async add(kind: string, position: THREE.Vector3, turn = 0, size = 1): Promise<Placed> {
    await this.objects.prepare(kind);
    const object = { kind, position: position.clone(), turn, size };
    this.history.do({
      apply: () => this.objects.add(object),
      revert: () => this.drop(object),
    });
    return object;
  }

  remove(object: Placed) {
    this.history.do({
      apply: () => this.drop(object),
      revert: () => this.objects.add(object),
    });
  }

  /** Beside itself. */
  async duplicate(object: Placed) {
    const beside = object.position.clone().add(new THREE.Vector3(1, 0, 0));
    this.choose(await this.add(object.kind, beside, object.turn, object.size));
  }

  /** While it is moved: nothing to undo yet. */
  preview(object: Placed, place: Partial<Place>) {
    Object.assign(object, place);
    this.objects.update();
    if (object === this.chosen) this.objects.mark(object);
  }

  /** It was at `before`, and stays where it is now. */
  settle(object: Placed, before: Place) {
    const after = placeOf(object);
    this.history.do({
      apply: () => this.preview(object, placeOf({ kind: "", ...after })),
      revert: () => this.preview(object, placeOf({ kind: "", ...before })),
    });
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

  private drop(object: Placed) {
    this.objects.remove(object);
    if (object === this.chosen) this.choose(null);
  }
}
