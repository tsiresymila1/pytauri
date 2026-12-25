// The time of day: one set of numbers per moment, read by the sky, the lamps and the houses.
import * as THREE from "three/webgpu";
import { mix, uniform, vec3 } from "three/tsl";
import type { Node } from "three/webgpu";
import { sunlight } from "./vehicleShadows";

export type Moment = "morning" | "noon" | "dusk" | "night";

type Look = {
  sky: [number, number, number]; // multiplies the photo
  ambient: number;
  sun: [color: number, intensity: number];
  haze: [number, number, number];
  lamps: number; // 0: off, 1: full
};

const LOOKS: Record<Moment, Look> = {
  morning: {
    sky: [1.15, 1.15, 1.15],
    ambient: 0.95,
    sun: [0xffdcb0, 4.2],
    haze: [1, 1, 1],
    lamps: 0,
  },
  noon: {
    sky: [1.4, 1.42, 1.45],
    ambient: 1.3,
    sun: [0xfff4e2, 5],
    haze: [1.15, 1.18, 1.22],
    lamps: 0,
  },
  dusk: {
    sky: [0.62, 0.42, 0.4],
    ambient: 0.45,
    sun: [0xff9a55, 1.9],
    haze: [0.5, 0.36, 0.34],
    lamps: 0.8,
  },
  night: {
    sky: [0.055, 0.075, 0.135],
    ambient: 0.19,
    sun: [0x8fb0ff, 0.9],
    haze: [0.05, 0.07, 0.12],
    lamps: 1,
  },
};

export const skyTint = uniform(new THREE.Vector3(1, 1, 1));
export const hazeTint = uniform(new THREE.Vector3(1, 1, 1));
/** How much the lamps of the town, the windows and the headlights shine. */
export const lamps = uniform(0);

/** Light from the whole sky. */
const ambient = uniform(1);

/**
 * What a matt surface sends back of the light of the sky and the ground, to use as its
 * emission. Grass, rock and leaves have no reflection worth the price of the real thing.
 */
export function skyLight(albedo: Node<"vec3">, up: Node<"float">): Node<"vec3"> {
  const light = mix(vec3(0.4, 0.38, 0.3), vec3(0.95, 1.1, 1.3), up.mul(0.5).add(0.5));
  return albedo.mul(light).mul(ambient);
}

export function setMoment(moment: Moment, scene: THREE.Scene, sun: THREE.DirectionalLight) {
  const look = LOOKS[moment];
  skyTint.value.set(...look.sky);
  hazeTint.value.set(...look.haze);
  lamps.value = look.lamps;
  sunlight.value = Math.min(1, look.sun[1]);
  scene.environmentIntensity = look.ambient;
  ambient.value = look.ambient;
  sun.color.setHex(look.sun[0]);
  sun.intensity = look.sun[1];
}
