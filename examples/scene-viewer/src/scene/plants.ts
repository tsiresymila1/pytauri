// Small plants, made here: there may be thousands of them.
import * as THREE from "three/webgpu";

export const PLANT = "plant:";
export const PLANTS: Record<string, string> = {
  "plant:grass": "Tall grass",
  "plant:flowers": "Flowers",
};
export const isPlant = (kind: string) => kind.startsWith(PLANT);

export function plantMeshes(kind: string): THREE.Mesh[] {
  const random = numbers(kind.length);
  const green = new THREE.MeshStandardMaterial({ color: 0x5e8a35, roughness: 0.9 });
  const blades = new THREE.Mesh(tuft(random, kind === "plant:grass" ? 26 : 12), green);
  if (kind === "plant:grass") return [blades];
  const petals = [0xe9c93f, 0xdb5f7a, 0xf2f0ea].map((color, i) => {
    const material = new THREE.MeshStandardMaterial({ color, roughness: 0.8 });
    return new THREE.Mesh(heads(random, 2 + i), material);
  });
  return [blades, ...petals];
}

/** Blades that leave the same foot, each made of two triangles that bend. */
function tuft(random: () => number, count: number) {
  const points: number[] = [];
  for (let i = 0; i < count; i++) {
    const turn = random() * 2 * Math.PI;
    const [x, z] = [Math.cos(turn), Math.sin(turn)];
    const foot = random() * 0.12;
    const [high, lean] = [0.16 + random() * 0.2, 0.03 + random() * 0.12];
    const wide = 0.006 + random() * 0.006;
    const at = (out: number, up: number, across: number) => [
      x * (foot + out) - z * across,
      up,
      z * (foot + out) + x * across,
    ];
    const [a, b] = [at(0, 0, -wide), at(0, 0, wide)];
    const [c, d] = [
      at(lean * 0.35, high * 0.6, -wide * 0.7),
      at(lean * 0.35, high * 0.6, wide * 0.7),
    ];
    points.push(...a, ...b, ...c, ...b, ...d, ...c, ...c, ...d, ...at(lean, high, 0));
  }
  return geometry(points);
}

function heads(random: () => number, count: number) {
  const points: number[] = [];
  for (let i = 0; i < count; i++) {
    const [x, z] = [(random() - 0.5) * 0.3, (random() - 0.5) * 0.3];
    const y = 0.2 + random() * 0.16;
    const size = 0.02 + random() * 0.015;
    for (let k = 0; k < 6; k++) {
      const [a, b] = [k, k + 1].map((n) => (n / 6) * 2 * Math.PI);
      const rim = (t: number) => [x + Math.cos(t) * size, y + size * 0.5, z + Math.sin(t) * size];
      points.push(x, y, z, ...rim(b), ...rim(a));
    }
  }
  return geometry(points);
}

function geometry(points: number[]) {
  const made = new THREE.BufferGeometry();
  made.setAttribute("position", new THREE.Float32BufferAttribute(points, 3));
  // lit from above, as a lawn: each blade on its own would sparkle
  const up = points.map((_, i) => (i % 3 === 1 ? 1 : 0));
  made.setAttribute("normal", new THREE.Float32BufferAttribute(up, 3));
  return made;
}

/** Always the same ones: a project looks the same each time. */
function numbers(seed: number) {
  let state = seed * 7919;
  return () => {
    state = (state * 16807 + 11) % 2147483647;
    return state / 2147483647;
  };
}
