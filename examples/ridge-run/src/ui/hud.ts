// What the player reads while driving.
import { byId, clock } from "./dom";

export const hud = {
  show(visible: boolean) {
    byId("hud").hidden = !visible;
  },

  update(speed: number, lapTime: number) {
    byId("kmh").textContent = String(Math.round(speed * 3.6));
    byId("time").textContent = clock(lapTime * 1000);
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
