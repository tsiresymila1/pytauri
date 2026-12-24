// Only the building, on the whole screen. The bar goes away when the mouse rests.
import { getCurrentWindow } from "pytauri-next/window";
import { byId } from "./dom";

const REST = 2500; // milliseconds

export class Presentation {
  private readonly button = byId<HTMLButtonElement>("present");
  private timer = 0;
  /** It started or ended. */
  onChange = () => {};

  constructor() {
    this.button.onclick = () => this.set(!this.on);
    addEventListener("pointermove", () => this.wake());
    addEventListener("keydown", () => this.wake());
  }

  get on() {
    return document.body.classList.contains("presenting");
  }

  async set(on: boolean) {
    document.body.classList.toggle("presenting", on);
    this.button.ariaPressed = String(on);
    this.wake();
    this.onChange();
    await getCurrentWindow().setFullscreen(on);
  }

  /** As a double click on the title bar: the largest size, or the one before. */
  async resize() {
    if (this.on) await this.set(false);
    else await getCurrentWindow().toggleMaximize();
  }

  private wake() {
    clearTimeout(this.timer);
    document.body.classList.remove("resting");
    if (this.on) this.timer = window.setTimeout(() => document.body.classList.add("resting"), REST);
  }
}
