// An agent thinks as an architect: metres, x to the east, y to the north, z up. The page
// has y up and z to the south.
import * as THREE from "three/webgpu";

export type Triple = [number, number, number];

export const toPage = ([x, y, z]: Triple) => new THREE.Vector3(x, z, -y);
export const fromPage = ({ x, y, z }: THREE.Vector3): Triple => [round(x), round(-z), round(y)];
/** Sizes have no direction. */
export const sizeToPage = ([wide, deep, high]: Triple) => new THREE.Vector3(wide, high, deep);
export const sizeFromPage = ({ x, y, z }: THREE.Vector3): Triple => [round(x), round(z), round(y)];

export const radians = (degrees: number) => (degrees * Math.PI) / 180;
export const degrees = (angle: number) => Math.round((angle * 180) / Math.PI);
export const round = (value: number) => Math.round(value * 1000) / 1000;
