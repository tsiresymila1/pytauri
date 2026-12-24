// The road: one strip along the centre line. The lines and the wear are in its shader.
import * as THREE from "three/webgpu";
import { float, fract, luminance, mix, smoothstep, texture, uv, vec2, vec3 } from "three/tsl";
import { besideRoad, RAIL, ROAD, type Track } from "../../sim/track";
import type { Assets } from "../assets";
import { gridGeometry } from "../gridGeometry";
import { bumps, bumpyNormal } from "./textures";

/** Across the road, from the left: metres from the centre, height. */
const PROFILE = [
  [RAIL + 3.2, -2.4],
  [RAIL + 1, -0.12],
  [ROAD + 0.3, -0.03],
  [ROAD / 2, 0],
  [-ROAD / 2, 0],
  [-ROAD - 0.3, -0.03],
  [-RAIL - 1, -0.12],
  [-RAIL - 3.2, -2.4],
];
const EDGE_LINE = ROAD - 0.55;
const DASH = 12; // metres from one dash to the next

export function buildRoad(track: Track, assets: Assets) {
  const { n, step } = track;
  const cols = PROFILE.length;
  const geometry = gridGeometry(n + 1, cols, (row, col) => {
    const [offset, height] = PROFILE[col];
    return besideRoad(track, row % n, offset, height);
  });
  const place = new Float32Array((n + 1) * cols * 2); // metres from the centre, along the road
  for (let i = 0; i < (n + 1) * cols; i++)
    place.set([PROFILE[i % cols][0], Math.floor(i / cols) * step], i * 2);
  geometry.setAttribute("uv", new THREE.BufferAttribute(place, 2));
  const mesh = new THREE.Mesh(geometry, roadMaterial(assets));
  mesh.receiveShadow = true;
  return mesh;
}

function roadMaterial({ asphalt, gravel, rock }: Assets) {
  const place = uv();
  const side = place.x.abs();
  const near = place.div(2.4);
  const patches = texture(rock.color, place.div(vec2(9, 31))).r;
  const grain = texture(gravel.color, place.div(1.7)).r;

  // tyres polish and darken two tracks in each lane
  const track = (at: number) => side.sub(at).div(0.42).pow(2).negate().exp();
  const wear = track(1.75).add(track(3.7));
  const tar = vec3(luminance(texture(asphalt.color, near).rgb))
    .mul(vec3(3.5, 3.4, 3.25))
    .mul(mix(0.78, 1.2, patches))
    .mul(wear.mul(-0.22).add(1));

  const line = (at: number, width: number) => smoothstep(width, width - 0.025, side.sub(at).abs());
  const dash = smoothstep(0.36, 0.355, fract(place.y.div(DASH)));
  const paint = line(EDGE_LINE, 0.075).max(line(0, 0.065).mul(dash));
  const worn = smoothstep(0.2, 0.5, grain.add(patches.mul(0.3)));

  const verge = smoothstep(ROAD, ROAD + 0.25, side.add(grain.sub(0.5).mul(0.7)));
  const surface = mix(tar, vec3(0.62), paint.mul(worn).mul(0.85));

  const material = new THREE.MeshStandardNodeMaterial();
  material.colorNode = mix(
    surface,
    texture(gravel.color, place.div(2.2)).rgb.mul(vec3(0.42, 0.37, 0.29)),
    verge,
  );
  material.normalNode = bumpyNormal(
    mix(
      bumps(asphalt.normal, near).mul(0.55),
      bumps(gravel.normal, place.div(2.2)).mul(0.9),
      verge,
    ),
  );
  material.roughnessNode = mix(float(0.82).sub(wear.mul(0.16)).sub(paint.mul(0.15)), 0.95, verge);
  return material;
}
