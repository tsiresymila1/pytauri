// The shape of the car: cross-sections drawn from the tail to the nose, joined smoothly.
import * as THREE from "three/webgpu";
import { gridGeometry } from "../gridGeometry";

/** [z, half width, bottom, top], metres. */
type Section = [number, number, number, number];

const HULL: Section[] = [
  [-2.08, 0.74, 0.4, 0.86],
  [-2.03, 0.83, 0.34, 0.93],
  [-1.85, 0.87, 0.28, 0.97],
  [-1.3, 0.905, 0.24, 0.975],
  [-0.4, 0.885, 0.23, 0.94],
  [0.5, 0.885, 0.23, 0.92],
  [1.2, 0.9, 0.24, 0.85],
  [1.7, 0.865, 0.25, 0.75],
  [2.0, 0.79, 0.28, 0.66],
  [2.08, 0.68, 0.33, 0.58],
];
const CABIN: Section[] = [
  [-1.98, 0.62, 0.8, 0.94],
  [-1.7, 0.68, 0.8, 1.12],
  [-1.2, 0.7, 0.8, 1.31],
  [-0.6, 0.71, 0.8, 1.38],
  [0.0, 0.71, 0.8, 1.34],
  [0.45, 0.71, 0.8, 1.14],
  [0.98, 0.69, 0.8, 0.86],
];
const LENGTHWISE = 72;
const AROUND = 56;

/** `square`: 1 is an ellipse, smaller is boxier. `lean`: how much the top is narrower. */
export const hullGeometry = () => loft(HULL, 0.27, 0.1);
export const cabinGeometry = () => loft(CABIN, 0.36, 0.24);

function loft(sections: Section[], square: number, lean: number) {
  const curve = smooth(sections);
  const round = (v: number) => Math.sign(v) * Math.abs(v) ** square;
  return gridGeometry(LENGTHWISE + 1, AROUND + 1, (row, col) => {
    // the first and last rows close the shape on a point
    const closed = row === 0 || row === LENGTHWISE;
    const [z, width, bottom, top] = curve(row / LENGTHWISE);
    const angle = (col / AROUND) * Math.PI * 2;
    const up = round(Math.sin(angle));
    const w = closed ? 0 : width * (1 - lean * Math.max(0, up) ** 2 - 0.07 * Math.max(0, -up));
    const y = (bottom + top) / 2 + (closed ? 0 : (up * (top - bottom)) / 2);
    return [w * round(Math.cos(angle)), y, z];
  });
}

/** A curve through all the sections. */
function smooth(sections: Section[]) {
  const through = (pick: (s: Section) => number) =>
    new THREE.CatmullRomCurve3(
      sections.map((s) => new THREE.Vector3(s[0], pick(s), 0)),
      false,
      "centripetal",
    );
  const [width, bottom, top] = [1, 2, 3].map((k) => through((s) => s[k]));
  return (t: number): Section => {
    const p = width.getPoint(t);
    return [p.x, p.y, bottom.getPoint(t).y, top.getPoint(t).y];
  };
}
