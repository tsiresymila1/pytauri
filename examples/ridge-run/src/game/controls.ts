// Keyboard, touch screen and gamepad, to the input of the car.
import type { Input } from "../sim/car";
import { TouchSteering } from "../ui/touch/touchSteering";
import { vibrate } from "../ui/vibrate";

const SCROLL_KEYS = new Set(["ArrowUp", "ArrowDown", "ArrowLeft", "ArrowRight", "Space"]);

export class Controls {
  readonly steering = new TouchSteering();
  private readonly down = new Set<string>();

  /** `onKey` gets each key pressed while `active()`, by its position on the keyboard. */
  constructor(active: () => boolean, onKey: (code: string) => void) {
    addEventListener("keydown", (e) => {
      if (!active()) return;
      if (SCROLL_KEYS.has(e.code)) e.preventDefault();
      if (e.repeat) return;
      this.down.add(e.code);
      onKey(e.code);
    });
    addEventListener("keyup", (e) => this.down.delete(e.code));
    for (const pad of document.querySelectorAll<HTMLElement>("#pads [data-code]"))
      this.listen(pad, onKey);
    addEventListener("blur", () => this.down.clear());
  }

  /** A button on the screen is a key; several can be held at once, one for each finger. */
  private listen(pad: HTMLElement, onKey: (code: string) => void) {
    const code = pad.dataset.code!;
    const press = (held: boolean) => {
      pad.classList.toggle("on", held);
      if (held) this.down.add(code);
      else this.down.delete(code);
    };
    pad.addEventListener("pointerdown", (e) => {
      e.preventDefault();
      pad.setPointerCapture(e.pointerId);
      press(true);
      vibrate(8);
      onKey(code);
    });
    for (const end of ["pointerup", "pointercancel"]) pad.addEventListener(end, () => press(false));
  }

  read(input: Input) {
    input.throttle = this.held("KeyW", "ArrowUp");
    input.brake = this.held("KeyS", "ArrowDown");
    input.steer = this.held("KeyA", "ArrowLeft") - this.held("KeyD", "ArrowRight");
    input.steer ||= this.steering.value;
    input.handbrake = this.held("Space") > 0;
    const pad = navigator.getGamepads?.().find((p) => p?.connected);
    if (pad) this.readPad(pad, input);
  }

  /** Where to look, in radians to the left; `null`: nowhere special. */
  look(): number | null {
    if (this.held("KeyB")) return Math.PI;
    const aside = this.held("KeyQ") - this.held("KeyE");
    if (aside) return aside * 1.25;
    const stick = navigator.getGamepads?.().find((p) => p?.connected)?.axes[2] ?? 0;
    return Math.abs(stick) > 0.2 ? -stick * Math.PI * 0.8 : null;
  }

  private held(...codes: string[]) {
    return codes.some((code) => this.down.has(code)) ? 1 : 0;
  }

  private readPad({ axes, buttons }: Gamepad, input: Input) {
    const stick = axes[0] ?? 0;
    if (Math.abs(stick) > 0.12) input.steer = -stick;
    input.throttle = Math.max(input.throttle, buttons[7]?.value ?? 0); // right trigger
    input.brake = Math.max(input.brake, buttons[6]?.value ?? 0); // left trigger
    input.handbrake ||= buttons[0]?.pressed ?? false;
  }
}
