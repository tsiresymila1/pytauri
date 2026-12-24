// What the left button of the mouse does in the view. The right button always moves the
// view sideways, and the wheel always zooms.
export interface Tool {
  readonly cursor: string;
  /** What a drag does to the view. */
  readonly drag: "turn" | "slide" | "zoom";
  enter?(): void;
  leave?(): void;
  /** Returns true to keep the drag for itself: the view does not move. */
  down?(e: PointerEvent): boolean;
  move?(e: PointerEvent): void;
  up?(e: PointerEvent): void;
  /** Down and up without moving. */
  click?(e: PointerEvent): void;
  double?(e: MouseEvent): void;
}
