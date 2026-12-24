// What is said of a building once it is open.
import type { Building, OpenScene } from "./building";

const STEP = 0.2; // metres from the ground up to the floor

/** Under the storey that is closest to zero: others are cellars. `null`: under the whole model. */
export function groundLevel({ storeys, elements }: Building): number | null {
  if (!storeys.length || elements.some((e) => e.kind === "Site")) return null; // it has its own ground
  const levels = storeys.map((s) => s.elevation);
  return levels.reduce((a, b) => (Math.abs(b) < Math.abs(a) ? b : a)) - STEP;
}

export const fileName = (path: string) => path.split(/[\\/]/).at(-1)!;

export function describe({ building, faces, faces_before }: OpenScene) {
  const triangles = `${faces.toLocaleString()} triangles`;
  if (building) {
    const rooms = building.rooms.length ? `, ${building.rooms.length} rooms` : "";
    return `${building.elements.length} elements${rooms}`;
  }
  return faces < faces_before
    ? `${triangles}, simplified from ${faces_before.toLocaleString()}`
    : triangles;
}
