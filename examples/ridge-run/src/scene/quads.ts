// Shared by the ground, the road and the rails: many coloured faces, one mesh.
import * as THREE from "three/webgpu";

export type Point = [number, number, number];

export const flatMaterial = (roughness = 0.95) =>
  new THREE.MeshStandardNodeMaterial({ vertexColors: true, flatShading: true, roughness });

/** Collects coloured quads, then makes one mesh of them: one draw call. */
export class QuadBuilder {
  private positions: number[] = [];
  private colors: number[] = [];
  private index: number[] = [];

  /** Corners in the order: near left, near right, far left, far right. */
  quad(corners: Point[], c: THREE.Color) {
    const first = this.positions.length / 3;
    for (const p of corners) this.vertex(p, c);
    this.index.push(first, first + 1, first + 2, first + 1, first + 3, first + 2);
  }

  vertex(p: Point, c: THREE.Color) {
    this.positions.push(...p);
    this.colors.push(c.r, c.g, c.b);
  }

  triangle(a: number, b: number, c: number) {
    this.index.push(a, b, c);
  }

  build(material: THREE.Material): THREE.Mesh {
    const g = new THREE.BufferGeometry();
    g.setAttribute("position", new THREE.Float32BufferAttribute(this.positions, 3));
    g.setAttribute("color", new THREE.Float32BufferAttribute(this.colors, 3));
    g.setIndex(this.index);
    g.computeVertexNormals();
    const mesh = new THREE.Mesh(g, material);
    mesh.receiveShadow = true;
    return mesh;
  }
}
