// Paint, glass and lamps. What sits flush in the body is drawn on it by its shader.
import * as THREE from "three/webgpu";
import { color, float, mix, positionLocal, smoothstep, uniform, vec2, vec3 } from "three/tsl";
import type { Node } from "three/webgpu";

const PAINT = 0x0b3f7d;
export const AXLES = [1.3, -1.32]; // z of the wheels
const ARCH = 0.385; // radius of the holes for the wheels

const { x, y, z } = positionLocal;
const side = x.abs();

/** 1 between `a` and `b`, with a soft edge. */
const between = (v: Node<"float">, a: number, b: number) =>
  smoothstep(a - 0.006, a + 0.006, v).mul(smoothstep(b + 0.006, b - 0.006, v));
const groove = (v: Node<"float">, at: number) => between(v, at - 0.004, at + 0.004);

/** `brake`: 0 to 1, how bright the rear lamps are. */
export function hullMaterial() {
  const brake = uniform(0);
  const front = z.greaterThan(1).select(float(1), 0);
  const rear = z.lessThan(-1.7).select(float(1), 0);
  const headlamp = between(y, 0.565, 0.655)
    .mul(smoothstep(0.38, 0.4, side))
    .mul(front)
    .mul(smoothstep(1.62, 1.66, z));
  const taillamp = between(y, 0.74, 0.8)
    .mul(smoothstep(0.2, 0.22, side))
    .mul(rear);
  const grille = between(y, 0.34, 0.47)
    .mul(smoothstep(0.52, 0.5, side))
    .mul(front)
    .mul(smoothstep(1.85, 1.9, z));
  const trim = smoothstep(0.335, 0.325, y)
    .max(grille)
    .max(between(y, 0.33, 0.46).mul(rear));
  const flank = smoothstep(0.6, 0.62, side).mul(between(y, 0.36, 0.9));
  const seams = groove(z, 0.72)
    .max(groove(z, -0.5))
    .mul(flank)
    .max(groove(z, 0.98).mul(smoothstep(0.7, 0.72, y)));

  const lamps = headlamp.max(taillamp);
  const dark = trim.max(seams);
  const material = new THREE.MeshPhysicalNodeMaterial();
  material.maskNode = outsideArches();
  const body = mix(color(PAINT), color(0x060607), dark);
  material.colorNode = mix(mix(body, vec3(0.06), headlamp), color(0x4a0404), taillamp);
  material.metalnessNode = float(0.45).mul(dark.max(lamps).oneMinus());
  material.roughnessNode = mix(mix(float(0.42), 0.8, dark), 0.12, lamps);
  material.clearcoatNode = dark.oneMinus();
  material.clearcoatRoughnessNode = float(0.03);
  material.emissiveNode = color(0xff1c0a)
    .mul(taillamp)
    .mul(brake.mul(5).add(0.35))
    .add(headlamp.mul(between(y, 0.585, 0.605)).mul(2.5));
  return { material, brake };
}

function outsideArches() {
  const away = AXLES.map((at) => vec2(z.sub(at), y.sub(0.33)).length().greaterThan(ARCH));
  return side.lessThan(0.55).or(away[0].and(away[1]));
}

/** Dark glass, with the roof and the pillars painted. */
export function cabinMaterial() {
  const roof = smoothstep(1.285, 1.295, y);
  const pillar = between(z, -0.52, -0.44).mul(smoothstep(0.35, 0.36, side));
  const windscreen = between(side, 0.5, 0.56).mul(z.greaterThan(0.02).select(float(1), 0));
  const painted = roof.max(windscreen);
  const material = new THREE.MeshPhysicalNodeMaterial({ clearcoat: 1, clearcoatRoughness: 0.02 });
  material.colorNode = mix(mix(color(0x05070a), color(PAINT), painted), color(0x040405), pillar);
  material.metalnessNode = painted.mul(0.45);
  material.roughnessNode = mix(float(0.08), 0.42, painted.max(pillar));
  return material;
}
