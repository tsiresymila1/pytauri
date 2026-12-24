// The meshes. Everything that repeats is instanced or merged: a few dozen draw calls.
import * as THREE from "three/webgpu";
import { color, mix, normalWorldGeometry, smoothstep } from "three/tsl";
import { mergeGeometries } from "three/addons/utils/BufferGeometryUtils.js";
import { RAIL, ROAD, type Track } from "./track";

const HAZE = 0xf3cdb0;

export function light(scene: THREE.Scene) {
  scene.fog = new THREE.Fog(HAZE, 90, 900);
  scene.backgroundNode = mix(
    color(HAZE),
    color(0x5f8fb8),
    smoothstep(0.02, 0.55, normalWorldGeometry.y),
  );
  scene.add(new THREE.HemisphereLight(0xcfe0ee, 0x9a8464, 2.1));
  const sun = new THREE.DirectionalLight(0xffd2a0, 3.4);
  sun.castShadow = true;
  sun.shadow.mapSize.set(2048, 2048);
  // only around the car: sharp shadows from one small map
  Object.assign(sun.shadow.camera, { left: -55, right: 55, top: 55, bottom: -55, near: 1, far: 320 });
  sun.shadow.normalBias = 0.08;
  sun.shadow.bias = -0.0004;
  scene.add(sun, sun.target);
  return sun;
}

export const SUN = new THREE.Vector3(-0.62, 0.42, 0.5).normalize();

const flat = (roughness = 0.95) =>
  new THREE.MeshStandardNodeMaterial({ vertexColors: true, flatShading: true, roughness });

function mesh(positions: number[], colors: number[], index: number[], material: THREE.Material) {
  const g = new THREE.BufferGeometry();
  g.setAttribute("position", new THREE.Float32BufferAttribute(positions, 3));
  g.setAttribute("color", new THREE.Float32BufferAttribute(colors, 3));
  g.setIndex(index);
  g.computeVertexNormals();
  const m = new THREE.Mesh(g, material);
  m.receiveShadow = true;
  return m;
}

export function buildWorld(track: Track): THREE.Group {
  const world = new THREE.Group();
  world.add(terrain(track), ribbon(track), rails(track), startLine(track), ...trees(track));
  world.traverse((o) => {
    o.matrixAutoUpdate = false; // nothing here moves
    o.updateMatrix();
  });
  return world;
}

function terrain({ grid, cell, heights }: Track) {
  const positions: number[] = [];
  const colors: number[] = [];
  const index: number[] = [];
  const grass = new THREE.Color(0x71804a);
  const dry = new THREE.Color(0xb19a5e);
  const rock = new THREE.Color(0x8b7a70);
  const c = new THREE.Color();
  const at = (r: number, k: number) =>
    heights[Math.max(0, Math.min(grid - 1, r)) * grid + Math.max(0, Math.min(grid - 1, k))];
  for (let r = 0; r < grid; r++) {
    for (let k = 0; k < grid; k++) {
      const y = at(r, k);
      positions.push((k - (grid - 1) / 2) * cell, y, (r - (grid - 1) / 2) * cell);
      const slope = Math.hypot(at(r, k + 1) - at(r, k - 1), at(r + 1, k) - at(r - 1, k)) / (2 * cell);
      c.lerpColors(grass, dry, Math.max(0, Math.min(1, (y - 40) / 90)));
      c.lerp(rock, Math.max(0, Math.min(1, (slope - 0.35) * 3)));
      c.offsetHSL(0, 0, (((r * 7919 + k * 104729) % 97) / 97 - 0.5) * 0.035);
      colors.push(c.r, c.g, c.b);
      if (r < grid - 1 && k < grid - 1) {
        const i = r * grid + k;
        index.push(i, i + grid, i + 1, i + 1, i + grid, i + grid + 1);
      }
    }
  }
  return mesh(positions, colors, index, flat());
}

/** Road, lines, kerbs and shoulders: one strip per colour across the road, one mesh. */
function ribbon({ n, road, tangent, curvature }: Track) {
  const positions: number[] = [];
  const colors: number[] = [];
  const index: number[] = [];
  const asphalt = new THREE.Color(0x4a4a50);
  const line = new THREE.Color(0xe9e2d2);
  const gravel = new THREE.Color(0x9c8a6c);
  const teal = new THREE.Color(0x1f7a78);
  // [left edge, right edge, drop of the left edge, drop of the right edge, colour of point i]
  type Band = [number, number, number, number, (i: number) => THREE.Color];
  const kerb = (side: number) => (i: number) =>
    curvature[i] * side < -0.012 || curvature[i] * side > 0.012 ? (i % 2 ? teal : line) : asphalt;
  const bands: Band[] = [
    [RAIL + 2.5, RAIL + 0.6, 2.2, 0.1, () => gravel],
    [RAIL + 0.6, ROAD, 0.1, 0, () => gravel],
    [ROAD, ROAD - 0.6, 0, 0, kerb(1)],
    [ROAD - 0.6, ROAD - 0.75, 0, 0, () => line],
    [ROAD - 0.75, 0.08, 0, 0, () => asphalt],
    [0.08, -0.08, 0, 0, (i) => (i % 4 < 2 ? line : asphalt)],
    [-0.08, -ROAD + 0.75, 0, 0, () => asphalt],
    [-ROAD + 0.75, -ROAD + 0.6, 0, 0, () => line],
    [-ROAD + 0.6, -ROAD, 0, 0, kerb(-1)],
    [-ROAD, -RAIL - 0.6, 0, 0.1, () => gravel],
    [-RAIL - 0.6, -RAIL - 2.5, 0.1, 2.2, () => gravel],
  ];
  for (let i = 0; i < n; i++) {
    for (const [left, right, dropL, dropR, paint] of bands) {
      const c = paint(i);
      const v = positions.length / 3;
      for (const j of [i, (i + 1) % n]) {
        const lx = tangent[j * 3 + 2]; // to the left of the road
        const lz = -tangent[j * 3];
        for (const [o, drop] of [[left, dropL], [right, dropR]]) {
          positions.push(road[j * 3] + lx * o, road[j * 3 + 1] - drop, road[j * 3 + 2] + lz * o);
          colors.push(c.r, c.g, c.b);
        }
      }
      index.push(v, v + 1, v + 2, v + 1, v + 3, v + 2);
    }
  }
  return mesh(positions, colors, index, new THREE.MeshStandardNodeMaterial({ vertexColors: true, roughness: 0.9 }));
}

function rails({ n, road, tangent }: Track) {
  const positions: number[] = [];
  const colors: number[] = [];
  const index: number[] = [];
  const steel = new THREE.Color(0xd8d2c6);
  const wood = new THREE.Color(0x6b4a34);
  const quad = (a: number, b: number, o: number, y0: number, y1: number, c: THREE.Color, part = 1) => {
    const v = positions.length / 3;
    for (const [j, k] of [[a, 0], [b, part]]) {
      const p = (m: number) => road[a * 3 + m] + (road[j * 3 + m] - road[a * 3 + m]) * (k || 0);
      const side = part < 1 ? a : j; // a post stays square to the road
      const lx = tangent[side * 3 + 2];
      const lz = -tangent[side * 3];
      for (const y of [y0, y1]) {
        positions.push(p(0) + lx * o, p(1) + y, p(2) + lz * o);
        colors.push(c.r, c.g, c.b);
      }
    }
    index.push(v, v + 1, v + 2, v + 1, v + 3, v + 2);
  };
  for (const o of [RAIL, -RAIL]) {
    for (let i = 0; i < n; i++) {
      const next = (i + 1) % n;
      quad(i, next, o, 0.5, 0.85, steel);
      quad(i, next, o + Math.sign(o) * 0.08, -0.3, 0.8, wood, 0.05);
    }
  }
  const material = flat(0.6);
  material.side = THREE.DoubleSide;
  const m = mesh(positions, colors, index, material);
  m.castShadow = true;
  return m;
}

function startLine({ road, tangent }: Track) {
  const group = new THREE.Group();
  const post = new THREE.MeshStandardNodeMaterial({ color: 0x1f7a78, roughness: 0.6 });
  const cloth = new THREE.MeshStandardNodeMaterial({ color: 0xe9e2d2, roughness: 0.9 });
  for (const side of [-1, 1]) {
    const pole = new THREE.Mesh(new THREE.BoxGeometry(0.35, 7, 0.35), post);
    pole.position.set(side * (RAIL + 0.5), 3, 0);
    group.add(pole);
  }
  const banner = new THREE.Mesh(new THREE.BoxGeometry(RAIL * 2 + 1.4, 1.1, 0.15), cloth);
  banner.position.y = 6;
  const stripe = new THREE.Mesh(new THREE.BoxGeometry(RAIL * 2 + 1.5, 0.3, 0.2), post);
  stripe.position.y = 6;
  group.add(banner, stripe);
  group.position.set(road[0], road[1], road[2]);
  group.rotation.y = Math.atan2(tangent[0], tangent[2]);
  group.traverse((o) => (o.castShadow = true));
  return group;
}

/** One instanced mesh per tile: the tiles out of view cost nothing. */
function trees({ trees, treeCount, grid, cell }: Track) {
  const paint = (g: THREE.BufferGeometry, hex: number) => {
    const c = new THREE.Color(hex);
    const count = g.attributes.position.count;
    g.setAttribute("color", new THREE.Float32BufferAttribute(Array(count).fill([c.r, c.g, c.b]).flat(), 3));
    return g.deleteAttribute("uv");
  };
  const pine = mergeGeometries([
    paint(new THREE.CylinderGeometry(0.18, 0.28, 1.6, 5, 1, true).translate(0, 0.8, 0), 0x5c4232),
    paint(new THREE.ConeGeometry(1.9, 3.4, 6, 1, true).translate(0, 2.9, 0), 0x3d5a3c),
    paint(new THREE.ConeGeometry(1.35, 3, 6, 1, true).translate(0, 4.9, 0), 0x4a6b43),
  ]);
  const material = flat();
  const tiles = new Map<number, number[]>();
  const half = (grid * cell) / 2;
  const TILE = 128;
  for (let i = 0; i < treeCount; i++) {
    const tx = Math.floor((trees[i * 4] + half) / TILE);
    const tz = Math.floor((trees[i * 4 + 2] + half) / TILE);
    const key = tz * 1000 + tx;
    if (!tiles.has(key)) tiles.set(key, []);
    tiles.get(key)!.push(i);
  }
  const o = new THREE.Object3D();
  return [...tiles.values()].map((ids) => {
    const m = new THREE.InstancedMesh(pine, material, ids.length);
    ids.forEach((i, k) => {
      o.position.set(trees[i * 4], trees[i * 4 + 1], trees[i * 4 + 2]);
      o.rotation.y = i;
      o.scale.setScalar(trees[i * 4 + 3]);
      o.updateMatrix();
      m.setMatrixAt(k, o.matrix);
    });
    m.computeBoundingSphere();
    m.castShadow = true;
    return m;
  });
}

export type CarMesh = { group: THREE.Group; body: THREE.Group; wheels: THREE.Object3D[]; brake: THREE.MeshStandardNodeMaterial };

/** A small boxy hatchback, front towards +Z. `ghost`: the translucent rival. */
export function buildCar(ghost = false): CarMesh {
  const make = (hex: number, roughness: number, metalness = 0) => {
    const m = new THREE.MeshStandardNodeMaterial({ color: ghost ? 0x9fe0d8 : hex, roughness, metalness, flatShading: true });
    if (ghost) Object.assign(m, { transparent: true, opacity: 0.32, depthWrite: false });
    return m;
  };
  const paint = make(0xd9672b, 0.35, 0.1);
  const glass = make(0x25323a, 0.15, 0.3);
  const dark = make(0x1d1d20, 0.8);
  const lamp = make(0xfff0c8, 0.3);
  const brake = make(0x5a1210, 0.4);
  // a side profile [z, y] extruded across the car
  const slab = (profile: [number, number][], width: number, material: THREE.Material) => {
    const shape = new THREE.Shape(profile.map(([z, y]) => new THREE.Vector2(z, y)));
    const g = new THREE.ExtrudeGeometry(shape, { depth: width, bevelEnabled: false });
    g.translate(0, 0, -width / 2).rotateY(-Math.PI / 2);
    return new THREE.Mesh(g, material);
  };
  const box = (w: number, h: number, d: number, x: number, y: number, z: number, m: THREE.Material) => {
    const b = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), m);
    b.position.set(x, y, z);
    return b;
  };
  const body = new THREE.Group();
  body.add(
    slab([[-1.92, 0.46], [-1.0, 0.3], [1.1, 0.3], [1.95, 0.4], [2.0, 0.66], [0.95, 0.9], [-1.85, 0.98], [-2.0, 0.7]], 1.74, paint),
    slab([[0.9, 0.88], [0.15, 1.38], [-1.35, 1.4], [-1.86, 0.95]], 1.46, glass),
    slab([[0.2, 1.36], [0.1, 1.43], [-1.5, 1.45], [-1.45, 1.38]], 1.5, paint),
    box(1.78, 0.14, 1.9, 0, 0.32, 0, dark),
    box(1.4, 0.05, 0.34, 0, 1.43, -1.6, dark),
    box(0.34, 0.14, 0.06, 0.6, 0.62, 1.99, lamp),
    box(0.34, 0.14, 0.06, -0.6, 0.62, 1.99, lamp),
    box(0.42, 0.13, 0.06, 0.6, 0.78, -1.97, brake),
    box(0.42, 0.13, 0.06, -0.6, 0.78, -1.97, brake),
  );
  const tyre = new THREE.CylinderGeometry(0.33, 0.33, 0.24, 14).rotateZ(Math.PI / 2);
  const hub = new THREE.BoxGeometry(0.26, 0.34, 0.1);
  const group = new THREE.Group();
  const wheels = [[0.8, 1.25], [-0.8, 1.25], [0.8, -1.38], [-0.8, -1.38]].map(([x, z]) => {
    const pivot = new THREE.Group(); // steers
    const spin = new THREE.Group(); // rolls
    spin.add(new THREE.Mesh(tyre, dark), new THREE.Mesh(hub, make(0xcfc8ba, 0.4)));
    pivot.add(spin);
    pivot.position.set(x, 0.33, z);
    group.add(pivot);
    return pivot;
  });
  group.add(body);
  if (!ghost) group.traverse((o) => (o.castShadow = true));
  return { group, body, wheels, brake };
}
