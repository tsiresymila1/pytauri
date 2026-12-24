// Grass around the camera, placed and bent by the GPU: the CPU never touches a blade.
import * as THREE from "three/webgpu";
import {
  cameraPosition,
  color,
  float,
  hash,
  instanceIndex,
  ivec2,
  mix,
  positionLocal,
  round,
  sin,
  smoothstep,
  textureLoad,
  time,
  transformNormalToView,
  uv,
  varying,
  vec2,
  vec3,
} from "three/tsl";
import type { Node } from "three/webgpu";
import type { Track } from "../../sim/track";

const TUFTS = 45_000;
const FIELD = 84; // metres: a square of grass that follows the camera

export function buildGrass(track: Track) {
  const mesh = new THREE.Mesh(tuftGeometry(), grassMaterial(track));
  mesh.frustumCulled = false; // its place is only known by the shader
  mesh.receiveShadow = true;
  return mesh;
}

/** Four blades of two triangles, leaning apart. */
function tuftGeometry() {
  const geometry = new THREE.InstancedBufferGeometry();
  const positions: number[] = [];
  const uvs: number[] = [];
  for (let blade = 0; blade < 4; blade++) {
    const angle = blade * 2.4;
    const [sx, sz] = [Math.cos(angle), Math.sin(angle)];
    const [cx, cz] = [-sz * 0.09, sx * 0.09];
    const lean = 0.35 + blade * 0.08;
    const at = (side: number, y: number) =>
      positions.push(cx + sx * side - sz * lean * y * y, y, cz + sz * side + sx * lean * y * y);
    const w = 0.022;
    (at(-w, 0), at(w, 0), at(w * 0.7, 0.55), at(-w, 0), at(w * 0.7, 0.55), at(-w * 0.7, 0.55));
    (at(-w * 0.7, 0.55), at(w * 0.7, 0.55), at(0, 1));
    uvs.push(0, 0, 1, 0, 1, 0.55, 0, 0, 1, 0.55, 0, 0.55, 0, 0.55, 1, 0.55, 0.5, 1);
  }
  geometry.setAttribute("position", new THREE.Float32BufferAttribute(positions, 3));
  geometry.setAttribute("uv", new THREE.Float32BufferAttribute(uvs, 2));
  geometry.instanceCount = TUFTS;
  return geometry;
}

function grassMaterial(track: Track) {
  const seed = (n: number) => hash(instanceIndex.add(n * TUFTS));
  // a fixed place in the world, repeated every FIELD metres: take the copy near the camera
  const home = vec2(seed(0), seed(1)).mul(FIELD);
  const place = home.add(round(cameraPosition.xz.sub(home).div(FIELD)).mul(FIELD));
  const ground = groundAt(track, place);
  const height = ground.x;
  const toRoad = ground.y;

  const far = place.sub(cameraPosition.xz).length();
  const size = mix(0.22, 0.62, seed(2).mul(seed(3)))
    .mul(smoothstep(FIELD / 2, FIELD / 3, far))
    .mul(smoothstep(10.6, 12.5, toRoad.add(seed(4).mul(1.5))));
  const turn = seed(5).mul(6.283);
  const blade = positionLocal.mul(vec3(1, size, 1));
  const [c, s] = [turn.cos(), turn.sin()];
  const wind = sin(time.mul(2.1).add(place.x.mul(0.35)).add(place.y.mul(0.2)))
    .mul(0.09)
    .add(0.05);
  const bend = positionLocal.y.pow(2).mul(size).mul(wind);

  const material = new THREE.MeshStandardNodeMaterial({ side: THREE.DoubleSide });
  material.positionNode = vec3(
    blade.x.mul(c).sub(blade.z.mul(s)).add(place.x).add(bend),
    blade.y.add(height).sub(0.04),
    blade.x.mul(s).add(blade.z.mul(c)).add(place.y),
  );
  const dry = varying(seed(6));
  const tip = mix(color(0x6f7a35), color(0xb59c5c), dry.mul(dry));
  material.colorNode = mix(tip.mul(0.28), tip, uv().y);
  material.normalNode = transformNormalToView(vec3(0, 1, 0)); // lit like the ground under it
  material.roughnessNode = float(0.85);
  return material;
}

/** Height and distance to the road, read between the points of the grid. */
function groundAt({ grid, cell, heights, distance }: Track, place: Node<"vec2">) {
  const data = new Float32Array(grid * grid * 2);
  for (let i = 0; i < grid * grid; i++) data.set([heights[i], distance[i]], i * 2);
  const map = new THREE.DataTexture(data, grid, grid, THREE.RGFormat, THREE.FloatType);
  map.needsUpdate = true;
  const at = place
    .div(cell)
    .add((grid - 1) / 2)
    .clamp(0, grid - 1.001);
  const corner = at.floor();
  const t = at.sub(corner);
  const read = (x: number, y: number) => textureLoad(map, ivec2(corner).add(ivec2(x, y))).xy;
  return mix(mix(read(0, 0), read(1, 0), t.x), mix(read(0, 1), read(1, 1), t.x), t.y).toVar();
}
