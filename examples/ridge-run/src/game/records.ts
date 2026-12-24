// What Python keeps: the roads and the best laps.
import * as api from "../client/apiClient";
import { parseTrack } from "../sim/track";
import type { Best } from "./race";

export const fetchTrack = async (seed: number) => parseTrack(await api.trackLoad({ seed }));

/** The loops of the engine, see services/engine.py. */
export const fetchEngine = () => api.soundEngine();

export const fetchBest = (seed: number, traffic: boolean): Promise<Best | null> =>
  api.recordGet({ seed, traffic });

export async function saveBest(seed: number, traffic: boolean, best: Best) {
  await api.recordSave({ seed, traffic, ...best });
}
