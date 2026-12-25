// Sky, sunlight and haze. The photographed sky lights the scene and shows in the paint.
import * as THREE from "three/webgpu";
import {
  cameraPosition,
  color,
  densityFogFactor,
  fog,
  mix,
  positionWorld,
  vec3,
  equirectUV,
  positionWorldDirection,
  texture,
} from "three/tsl";
import type { Assets } from "./assets";
import { BUDGET } from "./budget";
import { hazeTint, skyTint } from "./daylight";

/** Where the sun is in the picture, raised a little so that it reaches the road. */
export const SUN = new THREE.Vector3(0.81, 0.46, 0.59).normalize();
const SHADOW_RANGE = 78; // metres around the car
const SHADOW_STEP = 11; // metres: the shadows are drawn again after this distance

export function addSky(scene: THREE.Scene, { sky, light }: Assets): THREE.DirectionalLight {
  sky.mapping = THREE.EquirectangularReflectionMapping;
  scene.backgroundNode = texture(sky, equirectUV(positionWorldDirection)).rgb.mul(skyTint);
  light.mapping = THREE.EquirectangularReflectionMapping;
  paintGround(light);
  scene.environment = light;
  scene.fogNode = haze();

  const sun = new THREE.DirectionalLight();
  sun.castShadow = true;
  sun.shadow.mapSize.set(BUDGET.shadowMap, BUDGET.shadowMap);
  const r = SHADOW_RANGE;
  Object.assign(sun.shadow.camera, { left: -r, right: r, top: r, bottom: -r, near: 1, far: 320 });
  sun.shadow.normalBias = 0.06;
  sun.shadow.bias = -0.0004;
  sun.shadow.autoUpdate = false; // see aimSun
  scene.add(sun, sun.target);
  return sun;
}

/** Draw the shadows around a point, but only when it is far enough from the last one. */
export function aimSun(sun: THREE.DirectionalLight, x: number, y: number, z: number) {
  const { position } = sun.target;
  if (Math.hypot(position.x - x, position.z - z) < SHADOW_STEP) return;
  position.set(x, y, z);
  sun.position.copy(position).addScaledVector(SUN, 160);
  sun.shadow.needsUpdate = true;
}

/** Draw them again soon, whatever the distance: something else changed. */
export const forgetShadows = (sun: THREE.DirectionalLight) =>
  void sun.target.position.set(1e6, 0, 0);

/** The haze takes the colour of the sky behind it: warm towards the sun, blue away. */
function haze() {
  const view = positionWorld.sub(cameraPosition).normalize();
  const towardsSun = view
    .dot(vec3(SUN.x, SUN.y, SUN.z))
    .max(0)
    .pow(5);
  return fog(
    mix(color(0x8fa6bf), color(0xf0d9b8), towardsSun).mul(hazeTint),
    densityFogFactor(0.00105),
  );
}

/** The photo has a mirror of the sky below the horizon: put earth there instead. */
function paintGround(light: THREE.DataTexture) {
  const { data, width, height } = light.image as {
    data: Uint16Array;
    width: number;
    height: number;
  };
  const earth = [0.13, 0.12, 0.08, 1].map((v) => THREE.DataUtils.toHalfFloat(v));
  for (let i = (width * height) / 2; i < width * height; i++) data.set(earth, i * 4);
  light.needsUpdate = true;
}
