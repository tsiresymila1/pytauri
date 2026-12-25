// The settings at work: each one changes a part of the game.
import type { Sound } from "../audio/sound";
import { VIEWS } from "../scene/cameras";
import type { FrameRate } from "../scene/frameRate";
import type { Stage } from "../scene/stage";
import { hud } from "../ui/hud";
import { Options } from "../ui/options";
import type { View } from "../scene/view";
import type { TouchSteering } from "../ui/touch/touchSteering";
import { loadSettings, saveSettings, type Settings } from "./settings";

type Parts = {
  view: View;
  stage: Stage;
  sound: Sound;
  frameRate: FrameRate;
  steering: TouchSteering;
};
/** What takes more than a call. */
type Events = { onLight(): void; onRules(): void };

export class Preferences {
  readonly values = loadSettings();
  private readonly options = new Options(this.values, (name) => this.apply(name));
  private readonly parts: Parts;
  private readonly events: Events;

  constructor(parts: Parts, events: Events) {
    this.parts = parts;
    this.events = events;
  }

  applyAll() {
    for (const name of [
      "view",
      "moment",
      "brightness",
      "ghost",
      "units",
      "quality",
      "volume",
      "steering",
    ] as const)
      this.apply(name);
  }

  nextView() {
    const { view } = this.values;
    this.set("view", VIEWS[(VIEWS.indexOf(view) + 1) % VIEWS.length]);
  }

  mute() {
    this.set("volume", this.values.volume === "0" ? "50" : "0");
  }

  private set<Name extends keyof Settings>(name: Name, value: Settings[Name]) {
    this.values[name] = value;
    this.options.show(this.values);
    this.apply(name);
  }

  private apply(name: keyof Settings) {
    const { values } = this;
    const { view, stage, sound, frameRate, steering } = this.parts;
    saveSettings(values);
    if (name === "view") {
      stage.look(values.view);
      sound.setInside(values.view === "driver");
    }
    if (name === "moment") this.events.onLight();
    if (name === "traffic" || name === "difficulty") this.events.onRules();
    if (name === "brightness") view.setBrightness(Number(values.brightness) / 100);
    if (name === "ghost") stage.ghost = values.ghost === "on";
    if (name === "units") hud.units = values.units;
    if (name === "quality") frameRate.setQuality(values.quality);
    if (name === "volume") sound.setVolume(Number(values.volume) / 100);
    if (name === "steering") steering.choose(values.steering);
  }
}
