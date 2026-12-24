// Drawings at a true scale: plans, elevations and a section, on white paper. The camera is
// very far with a very long lens: lines stay parallel, to less than a millimetre on paper.
import * as THREE from "three/webgpu";
import type { Building } from "../building";
import { encode, inSize } from "./capture";
import type { Viewer } from "./viewer";

const PAPER = { width: 392, height: 247 }; // millimetres: what is free on an A3 sheet
const DOTS = 9; // pixels for a millimetre: 230 dpi
const SCALES = [20, 50, 100, 200, 250, 500, 1000];
const LENS = 0.9; // degrees
const PICTURES = 24; // averaged
const CUT = 1.2; // metres over the floor

export type Sheet = {
  title: string;
  width: number;
  height: number;
  scale?: number;
  north?: number;
};
type Look = { from: THREE.Vector3; wide: number; high: number };

/** `onSheet`: called with each one, in order. */
export async function drawAll(
  viewer: Viewer,
  building: Building | null,
  onSheet: (sheet: Sheet, picture: ArrayBuffer) => Promise<void>,
) {
  const view = { title: "View", ...PAPER, height: (PAPER.width * 9) / 16 };
  await onSheet(view, await take(viewer, view));

  const { camera, controls, section, environment, box } = viewer;
  const size = box.getSize(new THREE.Vector3());
  const before = {
    position: camera.position.clone(),
    target: controls.target.clone(),
    ...{ fov: camera.fov, near: camera.near, far: camera.far },
  };
  const draw = async (title: string, look: Look, north?: number) => {
    const scale = SCALES.find((s) => fits(look, s)) ?? SCALES.at(-1)!;
    const sheet = { title, ...PAPER, scale, north };
    aim(viewer, look.from, (PAPER.height * scale) / 1000);
    await onSheet(sheet, await take(viewer, sheet));
  };
  environment.paper(true);
  try {
    for (const { name, elevation } of building?.storeys ?? []) {
      section.clear();
      section.set("height", elevation + CUT);
      // the north at the top; not exactly from above, where up means nothing
      const from = new THREE.Vector3(0, 1, 1e-4);
      await draw(`Plan, ${name}`, { from, wide: size.x, high: size.z }, building?.site?.north ?? 0);
    }
    section.clear();
    const [x, z] = [new THREE.Vector3(1, 0, 0), new THREE.Vector3(0, 0, 1)];
    const long = { wide: size.x, high: size.y };
    const short = { wide: size.z, high: size.y };
    await draw("South elevation", { from: z, ...long });
    await draw("East elevation", { from: x, ...short });
    await draw("North elevation", { from: z.clone().negate(), ...long });
    await draw("West elevation", { from: x.clone().negate(), ...short });
    section.set("northSouth", (box.min.z + box.max.z) / 2);
    await draw("Section, looking north", { from: z, ...long });
  } finally {
    section.clear();
    environment.paper(false);
    Object.assign(camera, { fov: before.fov, near: before.near, far: before.far });
    camera.updateProjectionMatrix();
    viewer.framing.go(before.position, before.target, false);
  }
}

const fits = ({ wide, high }: Look, scale: number) =>
  (wide * 1000) / scale < PAPER.width * 0.94 && (high * 1000) / scale < PAPER.height * 0.94;

/** `high`: the metres seen from the bottom to the top of the picture. */
function aim({ camera, box, controls }: Viewer, from: THREE.Vector3, high: number) {
  const center = box.getCenter(new THREE.Vector3());
  const far = high / 2 / Math.tan(THREE.MathUtils.degToRad(LENS / 2));
  const deep = box.getSize(new THREE.Vector3()).length() * 1.5;
  camera.position.copy(center).addScaledVector(from.clone().normalize(), far);
  controls.target.copy(center);
  camera.lookAt(center);
  Object.assign(camera, { fov: LENS, near: Math.max(1, far - deep), far: far + deep });
  camera.updateProjectionMatrix();
}

async function take(viewer: Viewer, { width, height }: Sheet) {
  const size = { width: Math.round(width * DOTS), height: Math.round(height * DOTS) };
  const copy = Object.assign(document.createElement("canvas"), size);
  return inSize(viewer, size, async () => {
    viewer.renderFinely(PICTURES);
    copy.getContext("2d")!.drawImage(viewer.canvas, 0, 0);
    return encode(copy);
  });
}
