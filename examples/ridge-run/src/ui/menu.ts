// The menu: choose a road, start.
import { byId } from "./dom";
import { toggleFullscreen } from "./fullscreen";

const LAST_SEED = 999_999; // same limit as in api/track.py

export class Menu {
  private readonly seed = byId<HTMLInputElement>("seed");
  private readonly drive = byId<HTMLButtonElement>("drive");

  constructor(onDrive: (seed: number) => void, onRoad: (seed: number) => void) {
    byId("form").onsubmit = (e) => {
      e.preventDefault();
      onDrive(this.seed.valueAsNumber);
    };
    byId("fullscreen").onclick = () => toggleFullscreen();
    byId("random").onclick = () => {
      this.seed.value = String(Math.floor(Math.random() * (LAST_SEED + 1)));
      onRoad(this.seed.valueAsNumber);
    };
  }

  show(visible: boolean) {
    byId("menu").hidden = !visible;
    if (!visible) (document.activeElement as HTMLElement | null)?.blur(); // the keys drive
  }

  /** Under the title: the road and its record, or what went wrong. */
  describe(text: string) {
    byId("record").textContent = text;
  }

  busy(loading: boolean) {
    this.drive.disabled = loading;
  }
}
