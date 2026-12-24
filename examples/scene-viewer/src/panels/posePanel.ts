// The place, the size and the light of what is selected, in numbers.
import * as THREE from "three/webgpu";
import type { Editing, Pose } from "../editing";
import { nameOf } from "../scene/library";
import { isLamp } from "../scene/shapes";
import { byId } from "../ui/dom";
import { fill } from "../ui/fluid";

const field = (id: string) => byId<HTMLInputElement>(`pose-${id}`);
const degrees = (radians: number) => Math.round((radians * 180) / Math.PI);

export class PosePanel {
  private readonly editing: Editing;
  private readonly power = byId<HTMLInputElement>("lamp-power");
  private readonly warmth = byId<HTMLInputElement>("lamp-warmth");

  constructor(editing: Editing) {
    this.editing = editing;
    for (const id of ["x", "y", "z", "w", "h", "d"]) {
      field(id).oninput = () => this.drag();
      field(id).onchange = () => editing.drop();
    }
    field("turn").oninput = () => this.drag();
    field("turn").onchange = () => editing.drop();
    this.power.onchange = () => editing.adjust({ power: Number(this.power.value) });
    this.warmth.onchange = () => editing.adjust({ warmth: Number(this.warmth.value) });
    for (const slider of [this.power, this.warmth]) slider.oninput = () => this.writeLamp();
    editing.onChange(() => this.show());
    this.show();
  }

  private show() {
    const { pose, object } = this.editing;
    byId("pose").hidden = !pose;
    if (!pose) return;
    byId("pose-name").textContent = object ? nameOf(object.kind) : "";
    byId("pose-name").hidden = !object;
    const { position } = pose;
    const size = this.editing.original.multiply(pose.size);
    // north is up on a plan: it goes against z
    const values = {
      x: position.x,
      y: position.y,
      z: -position.z,
      w: size.x,
      h: size.y,
      d: size.z,
    };
    for (const [id, value] of Object.entries(values))
      if (document.activeElement !== field(id)) field(id).value = value.toFixed(2);
    field("turn").value = String(degrees(pose.turn));
    fill(field("turn"));
    byId("pose-turn-value").textContent = `${degrees(pose.turn)}°`;
    byId("lamp").hidden = !object || !isLamp(object.kind);
    if (!object) return;
    this.power.value = String(object.power);
    this.warmth.value = String(object.warmth);
    this.writeLamp();
  }

  private writeLamp() {
    for (const slider of [this.power, this.warmth]) fill(slider);
    byId("lamp-power-value").textContent = `${Math.round(Number(this.power.value) * 100)} %`;
    byId("lamp-warmth-value").textContent = `${this.warmth.value} K`;
  }

  private drag() {
    const number = (id: string) => Number(field(id).value) || 0;
    const { original } = this.editing;
    const wanted = new THREE.Vector3(number("w"), number("h"), number("d"));
    const pose: Pose = {
      position: new THREE.Vector3(number("x"), number("y"), -number("z")),
      turn: (number("turn") * Math.PI) / 180,
      size: wanted.divide(original).max(new THREE.Vector3(0.01, 0.01, 0.01)),
    };
    this.editing.drag(pose);
  }
}
