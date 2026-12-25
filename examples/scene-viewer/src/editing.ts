// What the user changes in the building and around it. Everything can be undone.
import * as THREE from "three/webgpu";
import type { Element } from "./building";
import { History } from "./history";
import type { Objects } from "./scene/objects";
import { type Placed, placed } from "./scene/placed";
import { ELEMENT } from "./scene/shapes";
import { type Change, type Shaper, unchanged } from "./scene/shaper";
import type { Visibility } from "./visibility";

/** Where something is, how it is turned, and its size compared with the original. */
export type Pose = { position: THREE.Vector3; turn: number; size: THREE.Vector3 };
type Lamp = Pick<Placed, "power" | "warmth">;

const copyOf = ({ position, turn, size }: Pose): Pose => ({
  position: position.clone(),
  turn,
  size: size.clone(),
});

export class Editing {
  readonly history = new History();
  private readonly objects: Objects;
  private readonly shaper: Shaper;
  private readonly visibility: Visibility;
  private readonly listeners: (() => void)[] = [];
  private chosen: Placed | null = null;
  private elements: Element[] = [];
  /** Before the drag that is going on. */
  private before: { pose: Pose; changes: Change[] } | null = null;

  constructor(objects: Objects, shaper: Shaper, visibility: Visibility) {
    this.objects = objects;
    this.shaper = shaper;
    this.visibility = visibility;
  }

  /** The object that is selected. */
  get object() {
    return this.chosen;
  }

  choose(object: Placed | null) {
    if (object) this.elements = [];
    this.chosen = object;
    this.objects.mark(object);
    this.tell();
  }

  /** Elements of the building are selected instead. */
  chooseElements(elements: Element[]) {
    if (elements.length) this.choose(null);
    this.elements = elements;
    this.tell();
  }

  /** What is selected changed, or its pose. */
  onChange(listener: () => void) {
    this.listeners.push(listener);
  }

  /** Of what is selected; of the last one when there are several. */
  get pose(): Pose | null {
    if (this.chosen) return copyOf(this.chosen);
    const last = this.elements.at(-1);
    if (!last) return null;
    const { move, turn, size } = this.shaper.changeOf(last.guid);
    const box = this.shaper.boxOf(last.guid);
    return { position: box.getCenter(new THREE.Vector3()).setY(box.min.y).add(move), turn, size };
  }

  /** The size it had, in metres. */
  get original(): THREE.Vector3 {
    const last = this.elements.at(-1);
    const box = this.chosen
      ? this.objects.shapeOf(this.chosen.kind)
      : last && this.shaper.boxOf(last.guid);
    const size = box?.getSize(new THREE.Vector3()) ?? new THREE.Vector3(1, 1, 1);
    return size.max(new THREE.Vector3(1e-3, 1e-3, 1e-3));
  }

  /** While it is dragged: nothing to undo yet. */
  drag(pose: Pose) {
    if (!this.before) {
      const changes = this.elements.map((e) => this.shaper.changeOf(e.guid));
      this.before = { pose: this.pose!, changes };
    }
    if (this.chosen) return this.put(this.chosen, pose);
    // the same movement for all of them
    const { pose: first, changes } = this.before;
    const moved = pose.position.clone().sub(first.position);
    const larger = pose.size.clone().divide(first.size);
    this.reshape(
      this.elements,
      changes.map(({ move, turn, size }) => ({
        move: move.clone().add(moved),
        turn: turn + pose.turn - first.turn,
        size: size.clone().multiply(larger),
      })),
    );
  }

  /** The drag is over: from now on it can be undone. */
  drop() {
    const { before, chosen, elements } = this;
    this.before = null;
    if (!before) return;
    if (chosen) {
      const after = copyOf(chosen);
      return this.history.do({
        apply: () => this.settle(() => this.put(chosen, copyOf(after))),
        revert: () => this.settle(() => this.put(chosen, copyOf(before.pose))),
      });
    }
    const after = elements.map((e) => this.shaper.changeOf(e.guid));
    this.history.do({
      apply: () => this.settle(() => this.reshape(elements, after)),
      revert: () => this.settle(() => this.reshape(elements, before.changes)),
    });
  }

  /** Back to how the file puts them. */
  restore() {
    const { elements } = this;
    const before = elements.map((e) => this.shaper.changeOf(e.guid));
    this.history.do({
      apply: () => this.settle(() => this.reshape(elements, elements.map(unchanged))),
      revert: () => this.settle(() => this.reshape(elements, before)),
    });
  }

  async add(kind: string, pose: Pose, lamp: Partial<Lamp> = {}): Promise<Placed> {
    await this.objects.prepare(kind);
    const object = placed(kind, { ...copyOf(pose), ...lamp });
    this.history.do({
      apply: () => this.objects.add(object),
      revert: () => this.forget(object),
    });
    return object;
  }

  /** Several at once, undone at once. */
  async addAll(added: Placed[]) {
    for (const kind of new Set(added.map((o) => o.kind))) await this.objects.prepare(kind);
    const mine = new Set(added);
    this.history.do({
      apply: () => this.objects.set([...this.objects.all, ...added]),
      revert: () => this.objects.set(this.objects.all.filter((o) => !mine.has(o))),
    });
  }

  /** Another one in its place, as when it is made of something else. */
  async replace(object: Placed, other: Placed) {
    await this.objects.prepare(other.kind);
    const swap = (a: Placed, b: Placed) => {
      this.objects.set(this.objects.all.map((o) => (o === a ? b : o)));
      if (a === this.chosen) this.choose(null);
    };
    this.history.do({ apply: () => swap(object, other), revert: () => swap(other, object) });
  }

  removeAll(objects: Placed[]) {
    const gone = new Set(objects);
    this.history.do({
      apply: () => this.objects.set(this.objects.all.filter((o) => !gone.has(o))),
      revert: () => this.objects.set([...this.objects.all, ...objects]),
    });
  }

  /** Where an object goes, by itself. Less than two points: it stays. */
  send(object: Placed, way: THREE.Vector3[]) {
    const before = object.way;
    const set = (points: THREE.Vector3[]) => {
      object.way = points;
      this.objects.update();
    };
    this.history.do({ apply: () => set(way), revert: () => set(before) });
  }

  /** What is selected goes away: objects for good, elements are hidden. */
  remove() {
    const { chosen, elements } = this;
    if (chosen)
      this.history.do({
        apply: () => this.forget(chosen),
        revert: () => this.objects.add(chosen),
      });
    else if (elements.length) this.hide(elements.map((e) => e.id));
  }

  hide(ids: number[]) {
    const shown = ids.filter((id) => !this.visibility.hidden.has(id));
    this.history.do({
      apply: () => this.visibility.show(shown, false),
      revert: () => this.visibility.show(shown, true),
    });
  }

  /** Beside itself. A copy of an element is an object: the building keeps its count. */
  async duplicate() {
    const { chosen, pose } = this;
    if (!pose) return;
    const kind = chosen?.kind ?? ELEMENT + this.elements.at(-1)!.guid;
    // on its thin side: a copy of a wall is in front of it, not in its length
    const { x, z } = this.original.multiply(pose.size);
    const [sin, cos] = [Math.sin(pose.turn), Math.cos(pose.turn)];
    const beside = x < z ? [cos, -sin] : [sin, cos];
    const far = Math.min(x, z) + 0.5;
    pose.position.add(new THREE.Vector3(beside[0] * far, 0, beside[1] * far));
    const { power, warmth } = chosen ?? placed(kind);
    this.choose(await this.add(kind, pose, { power, warmth }));
  }

  /** Of a lamp. `done`: the slider was released. */
  adjust(lamp: Partial<Lamp>) {
    const object = this.chosen;
    if (!object) return;
    const before = { power: object.power, warmth: object.warmth };
    const set = (values: Partial<Lamp>) => {
      Object.assign(object, values);
      this.objects.light();
      this.tell();
    };
    this.history.do({ apply: () => set(lamp), revert: () => set(before) });
  }

  private put(object: Placed, pose: Pose) {
    Object.assign(object, pose);
    this.objects.update();
    if (object === this.chosen) this.objects.mark(object);
    this.tell();
  }

  private reshape(elements: Element[], changes: Change[]) {
    elements.forEach((e, i) => this.shaper.set(e.guid, changes[i]));
    this.objects.redraw();
    this.tell();
  }

  /** What takes time, once the mouse is released: lamps and rain look for walls again. */
  private settle(change: () => void) {
    change();
    this.objects.settled();
  }

  private forget(object: Placed) {
    this.objects.remove(object);
    if (object === this.chosen) this.choose(null);
  }

  private tell() {
    for (const listener of this.listeners) listener();
  }
}
