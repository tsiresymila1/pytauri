// Which elements are hidden: the tree, the menus and the view agree on it.
import type { Viewer } from "./scene/viewer";

export class Visibility {
  readonly hidden = new Set<number>();
  private readonly viewer: Viewer;
  private readonly listeners: (() => void)[] = [];
  private count = 0;

  constructor(viewer: Viewer) {
    this.viewer = viewer;
  }

  /** Another building: everything is shown. */
  reset(count: number) {
    this.count = count;
    this.hidden.clear();
    this.tell();
  }

  show(ids: Iterable<number>, visible: boolean) {
    for (const id of ids) visible ? this.hidden.delete(id) : this.hidden.add(id);
    this.apply();
  }

  /** Hide the others. */
  only(ids: Iterable<number>) {
    const kept = new Set(ids);
    this.hidden.clear();
    for (let id = 0; id < this.count; id++) if (!kept.has(id)) this.hidden.add(id);
    this.apply();
  }

  all() {
    this.show([...this.hidden], true);
  }

  onChange(listener: () => void) {
    this.listeners.push(listener);
  }

  private apply() {
    const { states } = this.viewer;
    for (let id = 0; id < this.count; id++) states.show([id], !this.hidden.has(id));
    this.viewer.redrawAll();
    this.tell();
  }

  private tell() {
    for (const listener of this.listeners) listener();
  }
}
