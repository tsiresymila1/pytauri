// A click in the view selects, or adds a point to a distance. A drag only turns the camera.
import type { Selection } from "../building";
import type { Measures } from "../scene/measure";
import type { Picker } from "../scene/picker";
import type { Viewer } from "../scene/viewer";
import { byId, status } from "./dom";

const STILL = 4; // pixels

export function listenToPointer(
  viewer: Viewer,
  picker: Picker,
  measures: Measures,
  selection: Selection,
) {
  const measureButton = byId<HTMLButtonElement>("measure");
  let measuring = false;
  let down = { x: 0, y: 0 };

  const setMeasuring = (on: boolean) => {
    measuring = on;
    measureButton.ariaPressed = String(on);
    viewer.canvas.classList.toggle("measuring", on);
    if (!on) measures.clear();
    status(on ? "Click two points. Corners attract the pointer." : "");
  };

  const click = (x: number, y: number) => {
    const hit = picker.at(x, y);
    if (!measuring) return selection.set(hit?.element ?? null);
    if (!hit) return;
    const distance = measures.add(hit.point);
    measures.draw();
    if (distance !== null) status(`${distance.toFixed(3)} m`);
  };

  measureButton.onclick = () => setMeasuring(!measuring);
  viewer.canvas.onpointerdown = (e) => (down = { x: e.clientX, y: e.clientY });
  viewer.canvas.onpointerup = (e) => {
    if (Math.hypot(e.clientX - down.x, e.clientY - down.y) < STILL) click(e.clientX, e.clientY);
  };
  addEventListener("keydown", (e) => {
    if (e.key !== "Escape") return;
    if (measuring) setMeasuring(false);
    else selection.set(null);
  });
  viewer.onDraw.push(() => measures.draw());
  return { reset: () => setMeasuring(false) };
}
