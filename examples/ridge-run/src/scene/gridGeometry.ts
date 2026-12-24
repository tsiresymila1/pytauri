// A surface of rows and columns: the ground, the road, the rails and the car body are all
// one of these, bent differently.
import * as THREE from "three/webgpu";

export type Point = [x: number, y: number, z: number];

/** Faces look up when the columns go left to right and the rows go away from you. */
export function gridGeometry(rows: number, cols: number, at: (row: number, col: number) => Point) {
  const positions = new Float32Array(rows * cols * 3);
  const index = new Uint32Array((rows - 1) * (cols - 1) * 6);
  let k = 0;
  for (let row = 0; row < rows; row++) {
    for (let col = 0; col < cols; col++) {
      const i = row * cols + col;
      positions.set(at(row, col), i * 3);
      if (row === rows - 1 || col === cols - 1) continue;
      index.set([i, i + 1, i + cols, i + 1, i + cols + 1, i + cols], k);
      k += 6;
    }
  }
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute("position", new THREE.BufferAttribute(positions, 3));
  geometry.setIndex(new THREE.BufferAttribute(index, 1));
  geometry.computeVertexNormals();
  return geometry;
}
