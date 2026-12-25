// What Python keeps: the roads and the best laps.
import * as api from "../client/apiClient";
import { parseTrack } from "../sim/track";
import type { Best, RaceRules } from "./race";

export const fetchTrack = async (seed: number) => parseTrack(await api.trackLoad({ seed }));

/** The loops of the engine, see services/engine.py. */
export const fetchEngine = () => api.soundEngine();

/** Laps are only compared with those of the same rules. */
const category = ({ vehicles, difficulty }: RaceRules) => ({ traffic: vehicles > 0, difficulty });

export const fetchBest = (seed: number, rules: RaceRules): Promise<Best | null> =>
  api.recordGet({ seed, ...category(rules) });

export async function saveBest(seed: number, rules: RaceRules, best: Best) {
  await api.recordSave({ seed, ...category(rules), ...best });
}
