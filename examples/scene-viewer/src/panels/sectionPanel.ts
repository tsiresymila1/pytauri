// The cuts: a slider for each direction, and the plan of each storey.
import type { Building } from "../building";
import { AXES, type Axis } from "../scene/section";
import type { Viewer } from "../scene/viewer";
import { button, byId, h } from "../ui/dom";

const PLAN = 1.2; // metres over the floor: where plans are cut
const NAMES: Record<Axis, string> = {
  height: "Height",
  eastWest: "East to west",
  northSouth: "South to north",
};

export class SectionPanel {
  private readonly viewer: Viewer;
  private readonly sliders = new Map<Axis, HTMLInputElement>();

  constructor(viewer: Viewer) {
    this.viewer = viewer;
  }

  show(building: Building | null) {
    const { min, max } = this.viewer.box;
    const range: Record<Axis, [number, number]> = {
      height: [min.y, max.y],
      eastWest: [min.x, max.x],
      northSouth: [min.z, max.z],
    };
    byId("section-sliders").replaceChildren(
      ...AXES.map((axis) => this.slider(axis, ...range[axis])),
    );
    const plans = [...(building?.storeys ?? [])]
      .reverse()
      .map((s) => button(s.name, () => this.plan(s.elevation)));
    byId("section-plans").replaceChildren(
      ...plans,
      button("Whole building", () => this.reset()),
    );
  }

  /** Where each cut is. */
  get values() {
    const all = [...this.sliders].map(([axis, { value }]) => [axis, Number(value)]);
    return Object.fromEntries(all) as Record<Axis, number>;
  }

  set values(values: Record<Axis, number>) {
    for (const axis of this.sliders.keys()) this.set(axis, values[axis]);
  }

  /** The whole building, from where one is. */
  uncut() {
    this.viewer.section.clear();
    for (const slider of this.sliders.values()) slider.value = slider.max;
  }

  reset() {
    this.uncut();
    this.viewer.framing.lookAtModel();
    this.viewer.redrawAll();
  }

  /** Cut above a floor, seen from above. */
  plan(elevation: number, slowly = true) {
    this.set("height", elevation + PLAN);
    this.viewer.framing.lookFromAbove(slowly);
  }

  /** All the way: nothing is cut. */
  most(axis: Axis) {
    return Number(this.sliders.get(axis)!.max);
  }

  set(axis: Axis, limit: number) {
    const slider = this.sliders.get(axis)!;
    slider.value = String(limit);
    this.apply(axis, slider);
  }

  private slider(axis: Axis, min: number, max: number) {
    const margin = (max - min) * 0.01; // all the way right: nothing is cut
    const input = h("input", {
      type: "range",
      min: String(min),
      max: String(max + margin),
      step: "0.01",
    });
    input.value = input.max;
    input.oninput = () => this.apply(axis, input);
    this.sliders.set(axis, input);
    return h("label", {}, NAMES[axis], input);
  }

  private apply(axis: Axis, { value, max }: HTMLInputElement) {
    this.viewer.section.set(axis, Number(value) >= Number(max) - 0.01 ? null : Number(value));
    this.viewer.redraw(); // the sun still sees the whole building: a cut room keeps its light
  }
}
