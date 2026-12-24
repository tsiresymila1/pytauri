// The screen that hides everything until it is ready. Its look is in index.html, so that it
// is there from the first moment, before any other file.
import { byId } from "./dom";

export const loading = {
  /** `share`: 0 to 1 of the whole. */
  show(text: string, share: number) {
    byId("loading").classList.remove("done");
    byId("loading-text").textContent = text;
    byId("loading-road").style.setProperty("--done", String(share));
  },

  /** Wait for it to be on the screen: what follows may keep the page busy. */
  async painted() {
    const frame = new Promise((ok) => requestAnimationFrame(() => setTimeout(ok)));
    await Promise.race([frame, new Promise((ok) => setTimeout(ok, 100))]); // hidden: no frames
  },

  hide() {
    byId("loading-road").style.setProperty("--done", "1");
    byId("loading").classList.add("done");
  },

  fail(reason: string) {
    byId("loading").classList.add("failed");
    byId("loading-text").textContent = reason;
  },
};
