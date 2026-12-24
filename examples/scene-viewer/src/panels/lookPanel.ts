// The look: lens, exposure, real materials or a white model.
import { setLens, setWhiteModel } from "../scene/look";
import type { Viewer } from "../scene/viewer";
import { byId } from "../ui/dom";

export class LookPanel {
  /** `onLife`: movement was stopped or started. */
  constructor(viewer: Viewer, onLife: () => void) {
    slider("lens", (millimetres) => {
      setLens(viewer.camera, millimetres);
      viewer.redraw();
      return `${millimetres} mm`;
    });
    slider("exposure", (stops) => {
      viewer.exposure = stops;
      return stops > 0 ? `+${stops}` : String(stops);
    });
    const life = byId<HTMLInputElement>("life");
    life.onchange = () => {
      viewer.life.on = life.checked;
      onLife();
    };
    const white = byId<HTMLInputElement>("white");
    white.onchange = () => {
      setWhiteModel(white.checked);
      viewer.redraw();
    };
  }
}

/** `apply` returns how the value is written. */
function slider(id: string, apply: (value: number) => string) {
  const input = byId<HTMLInputElement>(id);
  const show = () => (byId(`${id}-value`).textContent = apply(Number(input.value)));
  input.oninput = show;
  show();
}
