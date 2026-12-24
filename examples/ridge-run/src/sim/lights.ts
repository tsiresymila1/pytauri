// The traffic lights of the town: two crossings, the same colour in both directions.
import { ahead, type Track } from "./track";

export type LightColor = "green" | "amber" | "red" | "off";

const CYCLE: [LightColor, number][] = [
  ["green", 13],
  ["amber", 2.5],
  ["red", 9],
];
const PERIOD = CYCLE.reduce((sum, [, seconds]) => sum + seconds, 0);
const PLACES = [0.3, 0.74]; // along the town
export const STOP = 6; // metres from a crossing to the lines where cars stop

export class Lights {
  /** Where the crossings are: metres from the start line. */
  readonly crossings: number[];
  /** Off when there is no traffic: the lights blink and nobody stops. */
  working = true;
  private time = 0;
  private readonly track: Track;

  constructor(track: Track) {
    this.track = track;
    const { start, points } = track.town;
    this.crossings = PLACES.map((p) => Math.round(start + points * p) * track.step);
  }

  reset() {
    this.time = 0;
  }

  step(dt: number) {
    this.time += dt;
  }

  color(crossing: number): LightColor {
    if (!this.working) return this.time % 1.2 < 0.6 ? "amber" : "off";
    let t = (this.time + crossing * PERIOD * 0.45) % PERIOD;
    for (const [color, seconds] of CYCLE) {
      if (t < seconds) return color;
      t -= seconds;
    }
    return "red";
  }

  /** Metres to the next line where a car must stop now. `way`: 1 forward, -1 backward. */
  stopAhead(s: number, way: 1 | -1, speed: number): number {
    let nearest = Infinity;
    this.crossings.forEach((at, i) => {
      const color = this.working ? this.color(i) : "green";
      if (color === "green") return;
      const line = at - way * STOP;
      const distance = way > 0 ? ahead(this.track, s, line) : ahead(this.track, line, s);
      // too late to brake for an amber light
      if (color === "amber" && distance < (speed * speed) / 9) return;
      nearest = Math.min(nearest, distance);
    });
    return nearest;
  }

  /** Did a car going forward pass a red light between these two places? */
  passedRed(before: number, after: number): boolean {
    if (!this.working) return false;
    return this.crossings.some((at, i) => {
      const line = at - STOP;
      return before < line && after >= line && this.color(i) === "red";
    });
  }
}
