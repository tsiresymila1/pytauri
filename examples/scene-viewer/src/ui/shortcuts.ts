// The keys, as in any other application. Those of a browser do nothing here.
import type { Command } from "./commands";

type Mode = { readonly on: boolean; set(on: false): unknown };

/** Reload, print, find, zoom the page... */
const OF_A_BROWSER = ["mod+r", "mod+shift+r", "f5", "mod+p", "mod+f", "mod+g", "f3", "f7", "mod+u"];
const ZOOM = ["mod++", "mod+-", "mod+=", "mod+0"];

const isField = (target: EventTarget | null) =>
  target instanceof HTMLElement &&
  target.matches("input:not([type=range], [type=checkbox]), textarea");

function keysOfEvent(e: KeyboardEvent) {
  const key = e.key === "Delete" ? "backspace" : e.key.toLowerCase();
  return [(e.metaKey || e.ctrlKey) && "mod", e.shiftKey && "shift", key].filter(Boolean).join("+");
}

/** `inMenu`: the menu of the system answers to the keys with Command itself. */
export function listenToKeys(
  commands: Command[],
  inMenu: boolean,
  modes: Mode[],
  otherwise: () => void,
) {
  addEventListener("keydown", (e) => {
    const keys = keysOfEvent(e);
    if (keys === "escape") {
      if (e.repeat) return;
      const mode = modes.find((m) => m.on);
      return mode ? mode.set(false) : otherwise();
    }
    if (!import.meta.env.DEV && [...OF_A_BROWSER, ...ZOOM].includes(keys)) e.preventDefault();
    if (isField(e.target) || e.altKey) return; // writing: the keys are for the text
    const command = commands.find((c) => c.keys === keys);
    if (!command || (inMenu && keys.startsWith("mod"))) return;
    e.preventDefault();
    if (!e.repeat || keys.startsWith("mod")) command.run();
  });
}
