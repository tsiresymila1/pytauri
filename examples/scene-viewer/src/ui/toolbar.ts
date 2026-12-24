// The tools at the top of the window.
import type { Command } from "./commands";
import { keysOf } from "./commands";
import { byId, h } from "./dom";
import { slideMark } from "./fluid";
import { icon, type IconName } from "./icons";

export class Toolbar {
  private readonly buttons: Map<string, HTMLButtonElement>;

  constructor(tools: (Command & { icon: IconName })[]) {
    this.buttons = new Map(
      tools.map((tool) => {
        const button = h("button", { type: "button", title: `${tool.name} (${keysOf(tool)})` });
        button.ariaLabel = tool.name;
        button.append(icon(tool.icon));
        button.onclick = () => tool.run();
        return [tool.id, button];
      }),
    );
    byId("tools").replaceChildren(...this.buttons.values());
  }

  /** The one in the hand. */
  show(id: string) {
    for (const [own, button] of this.buttons) button.ariaPressed = String(own === id);
    slideMark(byId("tools"), this.buttons.get(id) ?? null);
  }
}
