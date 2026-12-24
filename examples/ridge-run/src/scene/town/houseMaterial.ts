// The walls: plaster, windows with their frames and shutters, shops on the ground floor.
import * as THREE from "three/webgpu";
import {
  attribute,
  color,
  floor,
  fract,
  hash,
  mix,
  normalLocal,
  positionGeometry,
  smoothstep,
  step,
  texture,
  vec2,
  vec3,
} from "three/tsl";
import type { Node } from "three/webgpu";
import type { Assets } from "../assets";
import { lamps } from "../daylight";
import { BASEMENT } from "./houses";

const FLOOR = 3.1; // metres, same as in services/town.py
const WINDOW = 2.6; // metres from one window to the next

/** 1 inside the rectangle from (x0, y0) to (x1, y1), in shares of a window. */
const inside = (p: Node<"vec2">, x0: number, y0: number, x1: number, y1: number) =>
  step(x0, p.x).mul(step(p.x, x1)).mul(step(y0, p.y)).mul(step(p.y, y1));

export function houseMaterial({ plaster }: Assets) {
  const size = attribute<"vec4">("size", "vec4"); // width, height, depth, tint
  const tint = size.w;
  const face = step(0.5, normalLocal.z.abs()); // 1 on the front and the back
  const wide = mix(size.z, size.x, face);
  const across = mix(positionGeometry.z, positionGeometry.x, face).mul(wide);
  const up = positionGeometry.y.mul(size.y.add(BASEMENT)).sub(BASEMENT);

  const columns = floor(wide.div(WINDOW));
  const place = vec2(across.div(wide).add(0.5).mul(columns), up.div(FLOOR));
  const cell = floor(place);
  const at = fract(place);
  const upstairs = step(1, cell.y).mul(step(cell.y, floor(size.y.div(FLOOR)).sub(1)));
  const ground = step(cell.y.abs(), 0.5);
  const shop = ground.mul(step(0.45, tint));

  // the sides have few windows
  const open = mix(step(0.7, hash(cell.x.add(tint.mul(97)))), 1, face);
  const opening = inside(at, 0.3, 0.26, 0.7, 0.78)
    .mul(upstairs.add(ground.sub(shop)))
    .add(inside(at, 0.05, 0.08, 0.95, 0.76).mul(shop))
    .mul(open);
  const frame = inside(at, 0.265, 0.225, 0.735, 0.81)
    .mul(upstairs.add(ground.sub(shop)))
    .add(inside(at, 0.0, 0.0, 1, 0.8).mul(shop))
    .mul(open);
  const bars = step(at.x.sub(0.5).abs(), 0.014)
    .max(step(at.y.sub(0.55).abs(), 0.009))
    .mul(upstairs);
  const shutters = inside(at, 0.11, 0.25, 0.26, 0.79)
    .add(inside(at, 0.74, 0.25, 0.89, 0.79))
    .mul(upstairs)
    .mul(open)
    .mul(face)
    .mul(step(0.35, fract(tint.mul(7.3))));

  // cream, ochre, rose, grey green: the plaster of a mountain town
  const warm = mix(color(0xe8dcc0), color(0xd9b27c), fract(tint.mul(3.7)));
  const cool = mix(color(0xd8a995), color(0xb9c0b0), fract(tint.mul(5.1)));
  const grain = texture(plaster.color, vec2(across, up).div(4).add(tint)).r.mul(1.7);
  const dirt = smoothstep(-0.2, 1.4, up).mul(0.35).add(0.65);
  const wall = mix(warm, cool, step(0.6, tint)).mul(grain).mul(dirt);
  const slats = fract(at.y.mul(26)).mul(0.4).add(0.7);
  const wood = mix(color(0x2f4a3c), color(0x5a3a26), step(0.5, fract(tint.mul(11)))).mul(slats);
  const glass = open.mul(opening).mul(bars.oneMinus());
  const ledge = smoothstep(0.045, 0.03, fract(up.div(FLOOR)).sub(0.985).abs()).mul(step(1, up));

  const painted = mix(mix(wall, vec3(0.72, 0.7, 0.66), frame.max(ledge)), wood, shutters);
  // the top of each window is in the shade of the wall
  const depth = smoothstep(0.8, 0.62, at.y).mul(0.75).add(0.25);
  const material = new THREE.MeshStandardNodeMaterial();
  material.colorNode = mix(painted, vec3(0.02, 0.026, 0.032).mul(depth), glass);
  material.roughnessNode = mix(0.92, 0.07, glass);
  material.metalnessNode = glass.mul(0.35);
  const lit = step(0.52, hash(cell.x.add(cell.y.mul(13)).add(tint.mul(571)).add(face.mul(3)))).max(
    shop,
  );
  const curtain = hash(cell.x.add(cell.y.mul(31)))
    .mul(0.6)
    .add(0.4);
  const indoors = mix(color(0xffb45e), color(0xffe3b0), hash(cell.y.add(tint.mul(37))));
  // the street lamps also reach the bottom of the walls
  const glow = smoothstep(9, 0, up).mul(0.022);
  material.emissiveNode = indoors
    .mul(glass)
    .mul(lit)
    .mul(curtain)
    .mul(1.3)
    .add(painted.mul(color(0xffb066)).mul(glow).mul(6))
    .mul(lamps);
  return material;
}
