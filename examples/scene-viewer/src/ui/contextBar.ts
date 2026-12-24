// What can be done with what is selected, over the bar of the view.
import type { Editing } from "../editing";
import type { Gizmo, Mode } from "../tools/gizmo";
import { byId, h } from "./dom";
import { slideMark } from "./fluid";
import { icon, type IconName } from "./icons";

type Action = { name: string; icon: IconName; run: () => unknown };

const MODES: { mode: Mode; name: string; icon: IconName }[] = [
  { mode: "translate", name: "Move (G)", icon: "move" },
  { mode: "rotate", name: "Turn (T)", icon: "rotate" },
  { mode: "scale", name: "Resize (S)", icon: "scale" },
];

export class ContextBar {
  private readonly gizmo: Gizmo;
  private readonly modes = h("div", { className: "modes" });
  private readonly buttons = new Map<Mode, HTMLButtonElement>();

  constructor(editing: Editing, gizmo: Gizmo, actions: Action[]) {
    this.gizmo = gizmo;
    for (const { mode, name, icon: own } of MODES) {
      const button = this.button({ name, icon: own, run: () => this.set(mode) });
      this.buttons.set(mode, button);
      this.modes.append(button);
    }
    const bar = byId("context");
    bar.replaceChildren(this.modes, ...actions.map((action) => this.button(action)));
    editing.onChange(() => {
      const on = editing.pose !== null;
      if (bar.inert === !on) return;
      bar.inert = !on;
      if (on) this.set(this.gizmo.mode);
    });
    bar.inert = true;
  }

  set(mode: Mode) {
    this.gizmo.mode = mode;
    for (const [own, button] of this.buttons) button.ariaPressed = String(own === mode);
    slideMark(this.modes, this.buttons.get(mode)!);
  }

  private button({ name, icon: own, run }: Action) {
    const button = h("button", { type: "button", className: "icon", title: name }, icon(own));
    button.ariaLabel = name;
    button.onclick = () => void run();
    return button;
  }
}
