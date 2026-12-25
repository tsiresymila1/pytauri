// The window behaves as one of the system, not as a page.
import { getCurrentWebview } from "pytauri-next/webview";
import { Menu, MenuItem, PredefinedMenuItem, Submenu } from "pytauri-next/menu";
import type { Command, Menu as MenuOf } from "./commands";

const none = (e: Event) => e.preventDefault();

export function behaveAsAnApp() {
  for (const event of ["contextmenu", "dragstart", "gesturestart"]) addEventListener(event, none);
  // outside a field, there is no text to select
  addEventListener("selectstart", (e) => {
    const node =
      e.target instanceof Element ? e.target : e.target && (e.target as Node).parentElement;
    if (!(node as Element | null)?.closest("input, .text")) e.preventDefault();
  });
}

/** Files over the window, then dropped on it. `at`: what is under them. */
export const listenToDrops = (
  onOver: (at: Element | null) => void,
  onFiles: (paths: string[], at: Element | null) => void,
) =>
  getCurrentWebview().onDragDropEvent(({ payload }) => {
    if (payload.type === "leave") return onOver(null);
    const { x, y } = payload.position;
    const at = document.elementFromPoint(x / devicePixelRatio, y / devicePixelRatio);
    if (payload.type !== "drop") return onOver(at);
    onOver(null);
    if (payload.paths.length) onFiles(payload.paths, at);
  });

/** The menu bar of macOS. */
export async function setAppMenu(name: string, menus: MenuOf[]) {
  const line = () => PredefinedMenuItem.new({ item: "Separator" });
  const system = (
    ...items: ("Hide" | "HideOthers" | "ShowAll" | "Quit" | "Cut" | "Copy" | "Paste")[]
  ) => Promise.all(items.map((item) => PredefinedMenuItem.new({ item })));
  const about = await PredefinedMenuItem.new({ item: { About: { name } } });
  const first = [about, await line(), ...(await system("Hide", "HideOthers", "ShowAll"))];
  const app = await Submenu.new({
    text: name,
    items: [...first, await line(), ...(await system("Quit"))],
  });
  const own = menus.map(async ({ name: text, commands }) => {
    const items = await Promise.all(commands.map((c) => (c ? itemOf(c) : line())));
    if (text === "Edit") items.push(await line(), ...(await system("Cut", "Copy", "Paste")));
    return Submenu.new({ text, items });
  });
  const menu = await Menu.new({ items: [app, ...(await Promise.all(own))] });
  await menu.setAsAppMenu();
}

/** A menu under the pointer. */
export async function popUp(commands: (Command | null)[]) {
  const items = commands.map((c) =>
    c ? itemOf(c) : PredefinedMenuItem.new({ item: "Separator" }),
  );
  await (await Menu.new({ items: await Promise.all(items) })).popup();
}

const itemOf = ({ name, keys, run }: Command) =>
  MenuItem.new({
    text: name,
    // a letter alone would be taken from the text fields
    accelerator: keys?.startsWith("mod") ? keys.replace("mod", "CmdOrCtrl") : undefined,
    action: () => void run(),
  });
