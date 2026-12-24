// Grass along the road, planted once, in stretches: only the near ones in view are drawn.
// The wind and the fading in the distance are the work of the GPU.
import * as THREE from "three/webgpu";
import {
  attribute,
  cameraPosition,
  color,
  cos,
  float,
  mix,
  positionGeometry,
  sin,
  smoothstep,
  time,
  transformNormalToView,
  uv,
  varying,
  vec3,
} from "three/tsl";
import { skyLight } from "../daylight";
import { besideRoad, inTown, type Track } from "../../sim/track";

const STRETCH = 8; // points of the road
const DENSITY = 60; // tufts for one point of the road, on each side
const NEAREST = 10.4; // metres from the centre line
const DEPTH = 15;
const VISIBLE = 58; // metres

type Stretch = { center: THREE.Vector3; mesh: THREE.Mesh };

export class Grass {
  readonly group = new THREE.Group();
  private readonly stretches: Stretch[] = [];

  constructor(track: Track) {
    const tuft = tuftGeometry();
    const material = grassMaterial();
    for (let from = 0; from < track.n; from += STRETCH) {
      const mesh = new THREE.Mesh(plant(track, from, tuft), material);
      mesh.geometry.boundingSphere = new THREE.Sphere(
        new THREE.Vector3(...besideRoad(track, Math.min(from + STRETCH / 2, track.n - 1), 0, 0)),
        STRETCH * track.step * 0.5 + NEAREST + DEPTH,
      );
      this.stretches.push({ center: mesh.geometry.boundingSphere.center, mesh });
      this.group.add(mesh);
    }
  }

  update(camera: THREE.Vector3) {
    for (const { center, mesh } of this.stretches)
      mesh.visible = center.distanceTo(camera) < VISIBLE + 20;
  }
}

/** One stretch: the place, the angle, the size and the dryness of each tuft. */
function plant(track: Track, from: number, tuft: THREE.BufferGeometry) {
  const places: number[] = [];
  const looks: number[] = [];
  for (let i = from; i < Math.min(from + STRETCH, track.n); i++) {
    if (inTown(track, i)) continue;
    for (let k = 0; k < DENSITY * 2; k++) {
      const offset = (NEAREST + DEPTH * Math.random() ** 1.6) * (k % 2 ? 1 : -1); // denser by the road
      const [x, , z] = besideRoad(track, i, offset, 0);
      const along = (Math.random() - 0.5) * track.step;
      const px = x + track.tangent[i * 3] * along;
      const pz = z + track.tangent[i * 3 + 2] * along;
      places.push(px, heightAt(track, px, pz) - 0.04, pz, Math.random() * 6.283);
      looks.push(0.3 + 0.55 * Math.random() * Math.random(), Math.random());
    }
  }
  const geometry = new THREE.InstancedBufferGeometry();
  geometry.setAttribute("position", tuft.attributes.position);
  geometry.setAttribute("uv", tuft.attributes.uv);
  geometry.setAttribute("place", new THREE.InstancedBufferAttribute(new Float32Array(places), 4));
  geometry.setAttribute("look", new THREE.InstancedBufferAttribute(new Float32Array(looks), 2));
  geometry.instanceCount = places.length / 4;
  return geometry;
}

/** The ground, between the points of the grid. */
function heightAt({ grid, cell, heights }: Track, x: number, z: number) {
  const at = (v: number) => Math.max(0, Math.min(grid - 1.001, v / cell + (grid - 1) / 2));
  const [col, row] = [Math.floor(at(x)), Math.floor(at(z))];
  const [u, v] = [at(x) - col, at(z) - row];
  const h = (r: number, c: number) => heights[(row + r) * grid + col + c];
  return (h(0, 0) * (1 - u) + h(0, 1) * u) * (1 - v) + (h(1, 0) * (1 - u) + h(1, 1) * u) * v;
}

/** Three blades of three triangles, leaning apart. */
function tuftGeometry() {
  const positions: number[] = [];
  const uvs: number[] = [];
  const w = 0.028;
  const blade: [side: number, up: number][] = [
    [-w, 0],
    [w, 0],
    [w * 0.7, 0.55],
    [-w, 0],
    [w * 0.7, 0.55],
    [-w * 0.7, 0.55],
    [-w * 0.7, 0.55],
    [w * 0.7, 0.55],
    [0, 1],
  ];
  for (let i = 0; i < 3; i++) {
    const [sx, sz] = [Math.cos(i * 2.4), Math.sin(i * 2.4)];
    const lean = 0.35 + i * 0.08;
    for (const [side, y] of blade) {
      const bend = lean * y * y + 0.09;
      positions.push(sx * side - sz * bend, y, sz * side + sx * bend);
      uvs.push(side > 0 ? 1 : 0, y);
    }
  }
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute("position", new THREE.Float32BufferAttribute(positions, 3));
  geometry.setAttribute("uv", new THREE.Float32BufferAttribute(uvs, 2));
  return geometry;
}

function grassMaterial() {
  const place = attribute<"vec4">("place", "vec4");
  const look = attribute<"vec2">("look", "vec2");
  const far = place.xz.sub(cameraPosition.xz).length();
  const size = look.x.mul(smoothstep(VISIBLE, VISIBLE * 0.6, far));
  const [c, s] = [cos(place.w), sin(place.w)];
  const { x, y, z } = positionGeometry;
  const wind = sin(time.mul(2.1).add(place.x.mul(0.35)).add(place.z.mul(0.2)))
    .mul(0.09)
    .add(0.05);

  const material = new THREE.MeshLambertNodeMaterial({ side: THREE.DoubleSide });
  material.positionNode = vec3(
    x.mul(c).sub(z.mul(s)).add(y.mul(y).mul(size).mul(wind)),
    y.mul(size),
    x.mul(s).add(z.mul(c)),
  ).add(place.xyz);
  const dry = varying(look.y);
  const tip = mix(color(0x6f7a35), color(0xb59c5c), dry.mul(dry));
  const albedo = mix(tip.mul(0.28), tip, uv().y);
  material.colorNode = albedo;
  material.emissiveNode = skyLight(albedo, float(1));
  material.normalNode = transformNormalToView(vec3(0, 1, 0)); // lit like the ground under it
  return material;
}
