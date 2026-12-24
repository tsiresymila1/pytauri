// The library of what can be put in and around the building.
import { open } from "pytauri-next/dialog";
import { FILE, GROUPS, nameOf, pictureOf } from "../scene/library";
import { byId, h } from "../ui/dom";
import { icon, type IconName } from "../ui/icons";

const FORMATS = ["glb", "gltf", "obj", "stl", "ply", "off"];
const DRAWN: Record<string, IconName> = {
  "lamp:bulb": "bulb",
  "lamp:spot": "spot",
  "shape:box": "box",
  "shape:cylinder": "cylinder",
  "shape:prism": "prism",
};

export class ObjectsPanel {
  private readonly take: (kind: string) => void;

  /** `take`: put an object of this kind in the hand. `everywhere`: a lamp in each room. */
  constructor(take: (kind: string) => void, everywhere: () => void) {
    this.take = take;
    const rooms = h("button", { type: "button" }, icon("bulb"), "Light every room");
    rooms.onclick = everywhere;
    byId("library").replaceChildren(
      ...GROUPS.flatMap(({ name, kinds }) => [
        h("h2", {}, name),
        h("div", { className: "cards" }, ...Object.keys(kinds).map((kind) => this.card(kind))),
        ...(name === "Lights" ? [rooms] : []),
      ]),
    );
    byId("object-file").onclick = () => this.ask();
  }

  private async ask() {
    const file = await open({ filters: [{ name: "3D model", extensions: FORMATS }] });
    if (file) this.take(FILE + file);
  }

  private card(kind: string) {
    const drawn = DRAWN[kind];
    const picture = drawn
      ? h("span", { className: "drawn" }, icon(drawn, 30))
      : h("img", { src: pictureOf(kind), alt: "", draggable: false });
    const card = h("button", { type: "button" }, picture, h("span", {}, nameOf(kind)));
    card.onclick = () => this.take(kind);
    return card;
  }
}
