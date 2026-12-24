// A fir: a trunk, and whorls of cards that each show a photographed branch.
import * as THREE from "three/webgpu";
import { mergeGeometries } from "three/addons/utils/BufferGeometryUtils.js";
import { gridGeometry } from "../gridGeometry";

/** Branches in the picture: left, right, base, tip, in texture coordinates. */
const BRANCHES = [
  [0.3, 0.65, 0.222, 0.602],
  [0.63, 0.96, 0.17, 0.55],
  [0.65, 0.94, 0.63, 0.965],
];
export const HEIGHT = 13;

/** `whorls` x `branches` cards: many close by, few far away. */
export function firGeometry(whorls: number, branches: number) {
  const parts: THREE.BufferGeometry[] = [trunk()];
  for (let w = 0; w < whorls; w++) {
    const up = w / (whorls - 1); // 0 at the lowest whorl, 1 at the top
    const y = HEIGHT * (0.12 + 0.86 * up);
    const length = 0.45 + 3.1 * (1 - up) ** 0.85;
    const count = Math.max(3, Math.round(branches * (1 - up * 0.45)));
    for (let b = 0; b < count; b++) {
      const angle = (b / count + w * 0.382) * Math.PI * 2;
      const uneven = 0.8 + 0.4 * (((w * 31 + b * 17) % 11) / 11);
      parts.push(branch(BRANCHES[(w + b) % 3], y, angle, length * uneven, 0.15 - up * 0.75));
    }
  }
  parts.push(
    branch(BRANCHES[1], HEIGHT * 0.94, 0, 1.5, -1.4),
    branch(BRANCHES[1], HEIGHT * 0.94, 1.57, 1.5, -1.4),
  );
  return mergeGeometries(parts);
}

/** Two quads, so that the branch droops. `pitch`: down when positive. */
function branch(
  [left, right, base, tip]: number[],
  y: number,
  angle: number,
  length: number,
  pitch: number,
) {
  const width = length * 1.15;
  const geometry = gridGeometry(3, 2, (row, col) => {
    const t = row / 2;
    return [(col - 0.5) * width, -(t ** 2) * length * 0.16, t * length];
  });
  const uvs: number[] = [];
  for (const t of [0, 0.5, 1])
    uvs.push(left, base + (tip - base) * t, right, base + (tip - base) * t);
  geometry.setAttribute("uv", new THREE.Float32BufferAttribute(uvs, 2));
  geometry.rotateX(pitch).rotateY(angle).translate(0, y, 0);
  return softNormals(geometry);
}

/** Lit as one round mass instead of as separate cards. */
function softNormals(geometry: THREE.BufferGeometry) {
  const { position, normal } = geometry.attributes;
  const v = new THREE.Vector3();
  for (let i = 0; i < position.count; i++) {
    v.set(position.getX(i), 0.9, position.getZ(i)).normalize();
    normal.setXYZ(i, v.x, v.y, v.z);
  }
  return geometry;
}

function trunk() {
  const geometry = new THREE.CylinderGeometry(0.04, 0.2, HEIGHT, 7, 1, true).translate(
    0,
    HEIGHT / 2,
    0,
  );
  const { uv } = geometry.attributes;
  // the strip of bark on the left of the picture
  for (let i = 0; i < uv.count; i++) uv.setXY(i, 0.02 + uv.getX(i) * 0.1, uv.getY(i));
  return geometry;
}
