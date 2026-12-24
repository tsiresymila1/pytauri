// Everything that can be done from a key or from a menu.
export type Command = {
  id: string;
  name: string;
  /** "mod+o": Command on a Mac, Control elsewhere. A letter alone: not while typing. */
  keys?: string;
  run: () => unknown;
};
export type Menu = { name: string; commands: (Command | null)[] }; // null: a line

export const IS_MAC = navigator.userAgent.includes("Mac");

/** How a key is written in a tooltip. */
export function keysOf({ keys = "" }: Command) {
  const names: Record<string, string> = IS_MAC
    ? { mod: "⌘", shift: "⇧", backspace: "⌫" }
    : { mod: "Ctrl+", shift: "Shift+", backspace: "Del" };
  return keys
    .split("+")
    .map((key) => names[key] ?? key.toUpperCase())
    .join("");
}
