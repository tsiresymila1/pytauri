// The weather, and how much of it.
import { type Kind, KINDS } from "../scene/weather";
import type { Ground } from "../scene/environment";
import type { Viewer } from "../scene/viewer";
import { byId, h } from "../ui/dom";
import { fill } from "../ui/fluid";
import { icon, type IconName } from "../ui/icons";

const NAMES: Record<Kind, string> = {
  clear: "Clear",
  cloudy: "Clouds",
  fog: "Fog",
  rain: "Rain",
  snow: "Snow",
};

export class WeatherPanel {
  /** The user chose another weather. */
  onChange = () => {};
  private readonly viewer: Viewer;
  private readonly amount = byId<HTMLInputElement>("strength");
  private readonly around = byId<HTMLSelectElement>("ground");
  private readonly chips: Map<Kind, HTMLButtonElement>;

  constructor(viewer: Viewer) {
    this.viewer = viewer;
    this.around.onchange = () => {
      this.ground = this.around.value as Ground;
      this.onChange();
    };
    this.chips = new Map(KINDS.map((kind) => [kind, this.chip(kind)]));
    byId("weather").replaceChildren(...this.chips.values());
    this.amount.oninput = () => this.choose(this.kind);
    this.set("clear", this.strength);
  }

  get kind() {
    return this.viewer.environment.weather.kind;
  }

  /** What is around the building. */
  get ground() {
    return this.viewer.environment.around;
  }

  set ground(ground: Ground) {
    this.around.value = ground;
    this.viewer.environment.around = ground;
    this.viewer.redraw();
  }

  get strength() {
    return Number(this.amount.value);
  }

  set(kind: Kind, strength: number) {
    this.amount.value = String(strength);
    fill(this.amount);
    this.viewer.environment.setWeather(kind, strength);
    this.viewer.redraw();
    for (const [own, chip] of this.chips) chip.ariaChecked = String(own === kind);
    byId("weather-amount").inert = kind === "clear";
    byId("strength-value").textContent = `${Math.round(strength * 100)} %`;
  }

  private choose(kind: Kind) {
    this.set(kind, this.strength);
    this.onChange();
  }

  private chip(kind: Kind) {
    const chip = h(
      "button",
      { type: "button", role: "radio" },
      icon(kind as IconName),
      NAMES[kind],
    );
    chip.onclick = () => this.choose(kind);
    return chip;
  }
}
