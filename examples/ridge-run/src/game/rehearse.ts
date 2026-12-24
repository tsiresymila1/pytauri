// Draw each kind of place once, behind the loading screen: the first time, the GPU stops to
// prepare its work, which would be felt while driving.
import type { Stage } from "../scene/stage";
import type { View } from "../scene/view";
import { loading } from "../ui/loading";
import type { Race } from "./race";

/** `draw`: one frame of the game. */
export async function rehearse(race: Race, stage: Stage, view: View, draw: () => void) {
  const { car } = race;
  const { start, points } = car.track.town;
  const places = [0, start - 25, start + Math.round(points / 2)];
  for (const [i, place] of places.entries()) {
    loading.show("Preparing the light", 0.8 + (0.18 * i) / places.length);
    await loading.painted();
    car.reset(place);
    stage.snapCamera();
    stage.showEverything(draw);
    await view.finished();
  }
  race.reset();
}
