// The look of the pictures: the lens, the light that enters, and the white model.
import * as THREE from "three/webgpu";
import { mix, uniform, vec3 } from "three/tsl";

const SENSOR = 24; // millimetres high, as on a full frame camera
const CARD = 0.82; // how white the cardboard of a model is

const white = uniform(0);

/** For the shaders: the colour of a solid, or cardboard. */
export const styled = (albedo: THREE.Node<"vec3">) => mix(albedo, vec3(CARD), white);

export const isWhiteModel = () => white.value > 0;
export const setWhiteModel = (on: boolean) => void (white.value = Number(on));

export function setLens(camera: THREE.PerspectiveCamera, millimetres: number) {
  camera.fov = THREE.MathUtils.radToDeg(2 * Math.atan(SENSOR / 2 / millimetres));
  camera.updateProjectionMatrix();
}
