// What is shown until the first picture is there.
import { byId } from "./dom";

const ENTRANCE = 1600; // milliseconds: see splash.css

export const splash = {
  /** `part`: how much is done, from 0 to 1. */
  step(text: string, part: number) {
    byId("splash-text").textContent = text;
    byId("splash-bar").style.setProperty("--part", String(part));
  },
  /** The view is ready: the panels come in. */
  leave() {
    const { classList } = document.body;
    classList.add("ready", "entering");
    setTimeout(() => {
      classList.remove("entering");
      byId("splash").remove();
    }, ENTRANCE);
  },
  /** It stays, with what went wrong. */
  fail(text: string) {
    byId("splash-text").textContent = text;
    byId("splash-bar").hidden = true;
  },
};
