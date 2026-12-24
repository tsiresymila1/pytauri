// The tool in hand, and the mouse that uses it.
import { MOUSE } from "three/webgpu";
import type { Viewer } from "../scene/viewer";
import type { Tool } from "./tool";

const STILL = 4; // pixels: less than this is a click
const DRAGS = { turn: MOUSE.ROTATE, slide: MOUSE.PAN, zoom: MOUSE.DOLLY };

export class Toolbox<Name extends string> {
  private readonly viewer: Viewer;
  private readonly tools: Record<Name, Tool>;
  private readonly first: Name;
  private name: Name;
  private start = { x: 0, y: 0 };
  private taken = false;
  /** Called with the name of the new tool. */
  onChange = (_: Name) => {};
  /** The right button, without a drag. */
  onMenu = (_: PointerEvent) => {};

  constructor(viewer: Viewer, tools: Record<Name, Tool>, first: Name) {
    this.viewer = viewer;
    this.tools = tools;
    this.first = this.name = first;
    const { canvas } = viewer;
    // before the camera controls, which listen to the same canvas
    canvas.addEventListener("pointerdown", (e) => this.down(e), { capture: true });
    canvas.addEventListener("pointermove", (e) => this.tool.move?.(e));
    canvas.addEventListener("pointerup", (e) => this.up(e));
    canvas.addEventListener("dblclick", (e) => this.tool.double?.(e));
    this.hold();
  }

  get current() {
    return this.name;
  }

  /** For Escape: is it something else than the first tool? */
  get on() {
    return this.name !== this.first;
  }

  set(name: Name | false) {
    this.tool.leave?.();
    this.name = name || this.first;
    this.tool.enter?.();
    this.hold();
    this.onChange(this.name);
  }

  private get tool(): Tool {
    return this.tools[this.name];
  }

  private hold() {
    this.viewer.controls.mouseButtons.LEFT = DRAGS[this.tool.drag];
    this.viewer.canvas.style.cursor = this.tool.cursor;
  }

  private down(e: PointerEvent) {
    this.start = { x: e.clientX, y: e.clientY };
    if (e.button !== 0 || e.ctrlKey || !this.tool.down?.(e)) return;
    this.taken = true;
    e.stopImmediatePropagation(); // the camera stays still
    this.viewer.canvas.setPointerCapture(e.pointerId);
  }

  private up(e: PointerEvent) {
    const still = Math.hypot(e.clientX - this.start.x, e.clientY - this.start.y) < STILL;
    if (this.taken) this.tool.up?.(e);
    this.taken = false;
    if (!still) return;
    // on a Mac, Control and a click is a right click
    if (e.button === 2 || (e.button === 0 && e.ctrlKey)) this.onMenu(e);
    else if (e.button === 0) this.tool.click?.(e);
  }
}
