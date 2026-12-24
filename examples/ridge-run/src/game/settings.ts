// What the player chose, kept from one run to the next.
import type { ViewName } from "../scene/cameras";
import type { Moment } from "../scene/daylight";

export type Settings = {
  view: ViewName;
  moment: Moment;
  traffic: "none" | "light" | "heavy";
  units: "km/h" | "mph";
  quality: "auto" | "high" | "low";
  volume: string; // 0 to 100
};

export const VEHICLES = { none: 0, light: 12, heavy: 26 };

const KEY = "ridge-run.settings";
const DEFAULTS: Settings = {
  view: "chase",
  moment: "morning",
  traffic: "light",
  units: "km/h",
  quality: "auto",
  volume: "50",
};

export function loadSettings(): Settings {
  try {
    return { ...DEFAULTS, ...JSON.parse(localStorage.getItem(KEY) ?? "{}") };
  } catch {
    return { ...DEFAULTS }; // written by something else: start again
  }
}

export const saveSettings = (settings: Settings) =>
  localStorage.setItem(KEY, JSON.stringify(settings));
