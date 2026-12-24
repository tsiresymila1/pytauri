// The library of objects, and the one that is selected.
import { open } from "pytauri-next/dialog";
import { type Editing, placeOf } from "../editing";
import { FILE, GROUPS, nameOf, pictureOf } from "../scene/library";
import type { Placed } from "../scene/objects";
import { byId, h } from "../ui/dom";

const FORMATS = ["glb", "gltf", "obj", "stl", "ply", "off"];

export class ObjectsPanel {
  private readonly editing: Editing;
  private readonly take: (kind: string) => void;
  private readonly turn = byId<HTMLInputElement>("object-turn");
  private readonly size = byId<HTMLInputElement>("object-size");
  private before: ReturnType<typeof placeOf> | null = null;

  /** `take`: put an object of this kind in the hand. */
  constructor(editing: Editing, take: (kind: string) => void) {
    this.editing = editing;
    this.take = take;
    byId("library").replaceChildren(
      ...GROUPS.flatMap(({ name, kinds }) => [
        h("h2", {}, name),
        h("div", { className: "cards" }, ...Object.keys(kinds).map((kind) => this.card(kind))),
      ]),
    );
    byId("object-file").onclick = () => this.ask();
    byId("object-copy").onclick = () => editing.object && editing.duplicate(editing.object);
    byId("object-remove").onclick = () => editing.object && editing.remove(editing.object);
    for (const slider of [this.turn, this.size]) {
      slider.oninput = () => this.change();
      slider.onchange = () => this.settle();
    }
    editing.onChoose((object) => this.show(object));
    this.show(null);
  }

  /** The object that is selected, when it was changed from somewhere else. */
  show(object: Placed | null) {
    byId("object").hidden = !object;
    if (!object || this.before) return;
    byId("object-name").textContent = nameOf(object.kind);
    const degrees = Math.round((object.turn * 180) / Math.PI);
    this.turn.value = String(((degrees % 360) + 360) % 360);
    this.size.value = String(Math.round(object.size * 100));
    this.write();
  }

  private write() {
    byId("object-turn-value").textContent = `${this.turn.value}°`;
    byId("object-size-value").textContent = `${this.size.value} %`;
  }

  private change() {
    const { object } = this.editing;
    if (!object) return;
    this.before ??= placeOf(object);
    const turn = (Number(this.turn.value) * Math.PI) / 180;
    this.editing.preview(object, { turn, size: Number(this.size.value) / 100 });
    this.write();
  }

  private settle() {
    const { before } = this;
    this.before = null;
    if (before && this.editing.object) this.editing.settle(this.editing.object, before);
  }

  private async ask() {
    const file = await open({ filters: [{ name: "3D model", extensions: FORMATS }] });
    if (file) this.take(FILE + file);
  }

  private card(kind: string) {
    const picture = h("img", { src: pictureOf(kind), alt: "", draggable: false });
    const card = h("button", { type: "button" }, picture, h("span", {}, nameOf(kind)));
    card.onclick = () => this.take(kind);
    return card;
  }
}
