// Early morning: a low sun, a warm haze.
import * as THREE from "three/webgpu";
import { color, mix, normalWorldGeometry, smoothstep } from "three/tsl";

const HAZE = 0xf3cdb0;
const SUN_DIRECTION = new THREE.Vector3(-0.62, 0.42, 0.5).normalize();

/** Lights, sky and fog. Returns the sun, which follows the car. */
export function addLight(scene: THREE.Scene) {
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
  Object.assign(sun.shadow.camera, {
    left: -55,
    right: 55,
    top: 55,
    bottom: -55,
    near: 1,
    far: 320,
  });
  sun.shadow.normalBias = 0.08;
  sun.shadow.bias = -0.0004;
  scene.add(sun, sun.target);
  return sun;
}

/** Aim the shadow box at a point: the shadows are only drawn around it. */
export function aimSun(sun: THREE.DirectionalLight, x: number, y: number, z: number) {
  sun.target.position.set(x, y, z);
  sun.position.copy(sun.target.position).addScaledVector(SUN_DIRECTION, 160);
}
