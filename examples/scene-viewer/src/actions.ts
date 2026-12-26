// What the menus, the keys and the buttons can ask to the application.
import type { App, ToolName } from "./app";
import { type Command, type Menu } from "./ui/commands";
import { byId } from "./ui/dom";
import type { IconName } from "./ui/icons";

type Openers = {
  archicad: () => void;
  save: () => void;
  file: () => void;
  house: () => void;
  city: () => void;
};
type ToolCommand = Command & { icon: IconName };

export function actionsOf(app: App, open: Openers) {
  const { editing, toolbox } = app;
  const { history } = editing;
  const tool = (id: ToolName, name: string, keys: string, icon: IconName): ToolCommand => ({
    id,
    name,
    keys,
    icon,
    run: () => toolbox.set(id),
  });
  const command = (
    id: string,
    name: string,
    keys: string | undefined,
    run: () => unknown,
  ): Command => ({
    id,
    name,
    keys,
    run,
  });
  const tools = [
    tool("select", "Select", "v", "arrow"),
    tool("turn", "Turn", "o", "turn"),
    tool("slide", "Slide", "h", "hand"),
    tool("zoom", "Zoom", "z", "zoom"),
    tool("measure", "Measure", "m", "ruler"),
    tool("paint", "Paint", "b", "paint"),
  ];
  const examples = [
    command("house", "Larch House", undefined, open.house),
    command("city", "City", undefined, open.city),
  ];
  const menus: Menu[] = [
    {
      name: "File",
      commands: [
        command("open", "Open…", "mod+o", open.file),
        command("archicad", "Open from ArchiCAD", "mod+shift+o", open.archicad),
        ...examples,
        null,
        command("save", "Save As…", "mod+s", open.save),
        null,
        command("photo", "Take a Photo…", "p", () => byId("photo").click()),
        command("render", "Realistic Picture…", undefined, () => app.realistic.toggle()),
        command("board", "Presentation Board…", undefined, () => app.board.ask()),
        command("record", "Record", "r", () => app.record.toggle()),
        command("film", "Film", "k", () => app.film.set(!app.film.on)),
      ],
    },
    {
      name: "Edit",
      commands: [
        command("undo", "Undo", "mod+z", () => undoIn(document.activeElement) || history.undo()),
        command("redo", "Redo", "mod+shift+z", () => history.redo()),
        null,
        command(
          "all",
          "Select All",
          "mod+a",
          () => selectIn(document.activeElement) || app.selectAll(),
        ),
        command("none", "Deselect", "mod+d", () => app.deselect()),
        null,
        command("copy", "Duplicate", "d", () => editing.duplicate()),
        command("remove", "Remove", "backspace", () => editing.remove()),
        command("restore", "Back to the File", undefined, () => editing.restore()),
      ],
    },
    {
      name: "View",
      commands: [
        command("whole", "Whole Building", "0", () => app.section.reset()),
        command("walk", "Walk", "w", () => app.walk.on || app.walk.set(true)),
        command("screen", "Full Screen", "f", () => app.presentation.set(!app.presentation.on)),
        null,
        command("check", "Check the Project", undefined, () => app.tabs.open("schedule")),
        command("show", "Show All Elements", "mod+shift+h", () => app.visibility.all()),
      ],
    },
    { name: "Tools", commands: tools },
  ];
  return { menus, tools, examples };
}

/** The menu under the pointer, for what is there. */
export function menuAt(app: App, e: PointerEvent): (Command | null)[] {
  const { editing, selection, visibility } = app;
  const hit = app.picker.at(e.clientX, e.clientY);
  const entry = (name: string, run: () => unknown): Command => ({ id: name, name, run });
  if (hit?.object) {
    const { object } = hit;
    editing.choose(object);
    return [entry("Duplicate", () => editing.duplicate()), entry("Remove", () => editing.remove())];
  }
  const all = entry("Show All Elements", () => visibility.all());
  if (hit?.element == null) return [entry("Whole Building", () => app.section.reset()), all];
  if (!selection.ids.includes(hit.element)) selection.set([hit.element]);
  const { ids } = selection;
  return [
    entry("Hide", () => editing.hide(ids)),
    entry("Show Only This", () => visibility.only(ids)),
    all,
    null,
    entry("Change the Material…", () => app.toolbox.set("paint")),
    entry("Make a Copy", () => editing.duplicate()),
    entry("Back to the File", () => editing.restore()),
  ];
}

const isText = (element: Element | null): element is HTMLInputElement =>
  element instanceof HTMLInputElement && ["text", "number", "date"].includes(element.type);

/** In a field, the keys are for its text. */
function selectIn(element: Element | null) {
  if (isText(element)) element.select();
  return isText(element);
}

function undoIn(element: Element | null) {
  return isText(element) && document.execCommand("undo");
}
