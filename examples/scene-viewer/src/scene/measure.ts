// Distances between two points, drawn over the view.
import type * as THREE from "three/webgpu";
import type { Picker } from "./picker";

type Measure = { from: THREE.Vector3; to: THREE.Vector3 | null };

const SVG = "http://www.w3.org/2000/svg";

export class Measures {
  private readonly picker: Picker;
  private readonly layer: SVGSVGElement;
  private readonly measures: Measure[] = [];

  constructor(picker: Picker, layer: SVGSVGElement) {
    this.picker = picker;
    this.layer = layer;
  }

  /** The first point of a distance, or its second. Returns the distance when it is complete. */
  add(point: THREE.Vector3): number | null {
    const last = this.measures.at(-1);
    if (last && !last.to) {
      last.to = point;
      return last.from.distanceTo(point);
    }
    this.measures.push({ from: point, to: null });
    return null;
  }

  clear() {
    this.measures.length = 0;
    this.draw();
  }

  /** Follow the camera. */
  draw() {
    this.layer.replaceChildren(...this.measures.flatMap((m) => this.shapes(m)));
  }

  private shapes({ from, to }: Measure): SVGElement[] {
    const a = this.picker.toPage(from);
    if (!a.visible) return [];
    const dot = (x: number, y: number) => shape("circle", { cx: x, cy: y, r: 4 });
    if (!to) return [dot(a.x, a.y)];
    const b = this.picker.toPage(to);
    if (!b.visible) return [];
    const [x, y] = [(a.x + b.x) / 2, (a.y + b.y) / 2];
    const text = shape("text", { x, y: y - 9 });
    text.textContent = `${from.distanceTo(to).toFixed(2)} m`;
    const label = shape("rect", { x: x - 32, y: y - 24, width: 64, height: 21, rx: 4 });
    return [
      shape("line", { x1: a.x, y1: a.y, x2: b.x, y2: b.y }),
      dot(a.x, a.y),
      dot(b.x, b.y),
      label,
      text,
    ];
  }
}

function shape(name: string, attributes: Record<string, number>) {
  const element = document.createElementNS(SVG, name);
  for (const [key, value] of Object.entries(attributes)) element.setAttribute(key, String(value));
  return element;
}
