// The race waits: go on, start again, or back to the menu.
import { byId } from "./dom";

export class Pause {
  active = false;
  private readonly onPause: () => void;

  constructor(onPause: () => void, onRestart: () => void, onQuit: () => void) {
    this.onPause = onPause;
    byId("resume").onclick = () => this.set(false);
    byId("restart").onclick = onRestart;
    byId("quit").onclick = onQuit;
  }

  set(active: boolean) {
    this.active = active;
    byId("pause").hidden = !active;
    // the same choices as in the menu, without the difficulty: a lap has only one
    if (active) byId("pause-choices").append(byId("driving"), byId("light"));
    else {
      byId("more").before(byId("driving"));
      byId("options").before(byId("light"));
    }
    if (active) this.onPause();
  }
}
