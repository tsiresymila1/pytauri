// What the player reads while driving.
import { byId, clock } from "./dom";

const PER_UNIT = { "km/h": 3.6, mph: 2.23694 };

const BEAMS = { off: "Lights off", low: "Low beam", high: "High beam" };

type Engine = { revs: number; gear: number };

export const hud = {
  units: "km/h" as keyof typeof PER_UNIT,

  show(visible: boolean) {
    byId("hud").hidden = !visible;
  },

  /** `limit`: in m/s, in the town; `null` elsewhere. */
  update(speed: number, lapTime: number, limit: number | null, engine: Engine) {
    const show = (metresPerSecond: number) => Math.round(metresPerSecond * PER_UNIT[this.units]);
    byId("kmh").textContent = String(show(speed));
    byId("units").textContent = this.units;
    byId("time").textContent = clock(lapTime * 1000);
    byId("gear").textContent = String(engine.gear);
    byId("speed").style.setProperty("--revs", engine.revs.toFixed(3));
    const sign = byId("limit");
    sign.hidden = limit === null;
    if (limit !== null) sign.textContent = String(show(limit));
  },

  /** Which headlights are on, shown on their button. */
  beam(beam: keyof typeof BEAMS) {
    byId("beam").dataset.beam = beam;
  },

  sayBeam(beam: keyof typeof BEAMS) {
    this.say(BEAMS[beam], 900);
  },

  best(text: string) {
    byId("best").textContent = text;
  },

  performance(text: string) {
    byId("perf").textContent = text;
  },

  /** A line in the middle of the screen; `ms` 0: until the next one. */
  say(text: string, ms = 1600) {
    const line = byId("message");
    line.textContent = text;
    if (ms) setTimeout(() => line.textContent === text && (line.textContent = ""), ms);
  },
};
