// The library of what can be put in and around the building.
import { open } from "pytauri-next/dialog";
import { FILE, GROUPS, nameOf, pictureOf } from "../scene/library";
import type { BrushTool, Stroke } from "../tools/brushTool";
import { byId, h } from "../ui/dom";
import { icon, type IconName } from "../ui/icons";

const FORMATS = ["glb", "gltf", "obj", "stl", "ply", "off"];
const DRAWN: Record<string, IconName> = {
  "lamp:bulb": "bulb",
  "lamp:spot": "spot",
  "shape:box": "box",
  "shape:cylinder": "cylinder",
  "shape:prism": "prism",
  "street:road": "road",
  "street:crossing": "crossing",
  "plant:grass": "grass",
  "plant:flowers": "flower",
};

type Everywhere = { lamps: () => void; neighbours: () => void };

/** How they are put. */
export type Hand = "one" | Stroke;
const HANDS: { hand: Hand; name: string; icon: IconName }[] = [
  { hand: "one", name: "One by one", icon: "single" },
  { hand: "area", name: "Brush", icon: "brush" },
  { hand: "row", name: "In a row", icon: "row" },
];

export class ObjectsPanel {
  private hand: Hand = "one";
  private readonly take: (kind: string, hand: Hand) => void;

  /** `take`: put an object of this kind in the hand. `everywhere`: what is put at once. */
  constructor(take: (kind: string, hand: Hand) => void, brush: BrushTool, everywhere: Everywhere) {
    this.take = take;
    const button = (own: IconName, text: string, run: () => void) => {
      const made = h("button", { type: "button" }, icon(own), text);
      made.onclick = run;
      return made;
    };
    const more: Record<string, Node> = {
      Lights: button("bulb", "Light every room", everywhere.lamps),
      Surroundings: button("road", "A street and neighbours", everywhere.neighbours),
    };
    byId("library").replaceChildren(
      ...GROUPS.flatMap(({ name, kinds }) => [
        h("h2", {}, name),
        h("div", { className: "cards" }, ...Object.keys(kinds).map((kind) => this.card(kind))),
        ...(more[name] ? [more[name]] : []),
      ]),
    );
    byId("object-file").onclick = () => this.ask();
    this.hands();
    this.slider("brush-radius", (metres) => (brush.radius = metres), " m");
    this.slider("brush-spacing", (percent) => (brush.spacing = percent / 100), " %");
  }

  private hands() {
    const chips = HANDS.map(({ hand, name, icon: own }) => {
      const chip = h("button", { type: "button", role: "radio" }, icon(own), name);
      chip.ariaChecked = String(hand === this.hand);
      chip.onclick = () => {
        this.hand = hand;
        for (const other of chips) other.ariaChecked = String(other === chip);
        byId("brush").hidden = hand === "one";
      };
      return chip;
    });
    byId("hands").replaceChildren(...chips);
  }

  private slider(id: string, set: (value: number) => void, unit: string) {
    const input = byId<HTMLInputElement>(id);
    const show = () => {
      set(Number(input.value));
      byId(`${id}-value`).textContent = input.value + unit;
    };
    input.oninput = show;
    show();
  }

  private async ask() {
    const file = await open({ filters: [{ name: "3D model", extensions: FORMATS }] });
    if (file) this.take(FILE + file, "one");
  }

  private card(kind: string) {
    const drawn = DRAWN[kind];
    const picture = drawn
      ? h("span", { className: "drawn" }, icon(drawn, 30))
      : h("img", { src: pictureOf(kind), alt: "", draggable: false });
    const card = h("button", { type: "button" }, picture, h("span", {}, nameOf(kind)));
    card.onclick = () => this.take(kind, this.hand);
    return card;
  }
}
