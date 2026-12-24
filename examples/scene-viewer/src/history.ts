// Undo and redo.
type Change = { apply: () => void; revert: () => void };

export class History {
  private done: Change[] = [];
  private undone: Change[] = [];
  /** Called after each change, undone ones too. */
  onChange = () => {};

  /** Do it, and remember how to undo it. */
  do(change: Change) {
    change.apply();
    this.done.push(change);
    this.undone = [];
    this.onChange();
  }

  undo() {
    const change = this.done.pop();
    if (!change) return;
    change.revert();
    this.undone.push(change);
    this.onChange();
  }

  redo() {
    const change = this.undone.pop();
    if (!change) return;
    change.apply();
    this.done.push(change);
    this.onChange();
  }

  clear() {
    this.done = [];
    this.undone = [];
    this.onChange();
  }

  get canUndo() {
    return this.done.length > 0;
  }

  get canRedo() {
    return this.undone.length > 0;
  }
}
