// Moves the view by what is under the pointer: a drag keeps the wall under the mouse, and
// the wheel goes as fast as what it goes to is far. Close or distant, it feels the same.
import * as THREE from "three/webgpu";
import type { Picker } from "../scene/picker";
import type { Viewer } from "../scene/viewer";

const NEAREST = 1.2; // metres: closer than this, the wheel would never pass through a wall
const REST = 250; // milliseconds: after this, it is another turn of the wheel

export class Grip {
  private readonly viewer: Viewer;
  private readonly picker: Picker;
  private last = 0;

  constructor(viewer: Viewer, picker: Picker) {
    this.viewer = viewer;
    this.picker = picker;
    const { canvas, controls } = viewer;
    controls.zoomToCursor = true;
    // before the camera controls, which listen to the same canvas
    canvas.addEventListener("pointerdown", (e) => this.slides(e) && this.take(e), {
      capture: true,
    });
    canvas.addEventListener(
      "wheel",
      (e) => {
        if (e.timeStamp - this.last > REST) this.take(e);
        this.last = e.timeStamp;
      },
      { capture: true, passive: true },
    );
  }

  private slides({ button, ctrlKey, metaKey, shiftKey }: PointerEvent) {
    if (button === 2) return true;
    const own = this.viewer.controls.mouseButtons.LEFT === THREE.MOUSE.PAN;
    return button === 0 && own !== (ctrlKey || metaKey || shiftKey);
  }

  /** The controls work at the distance of their target: put it as far as what is there. */
  private take({ clientX, clientY }: MouseEvent) {
    const { camera, controls } = this.viewer;
    const point = this.picker.surfaceAt(clientX, clientY);
    const ahead = camera.getWorldDirection(new THREE.Vector3());
    const depth = point
      ? point.sub(camera.position).dot(ahead)
      : camera.position.distanceTo(controls.target);
    controls.target.copy(camera.position).addScaledVector(ahead, Math.max(NEAREST, depth));
  }
}
