// The place: sky, ground, and the sun where Python says it is.
import * as THREE from "three/webgpu";
import {
  color,
  equirectUV,
  mix,
  positionWorld,
  positionWorldDirection,
  smoothstep,
  texture,
  uniform,
  vec3,
} from "three/tsl";
import type { Assets } from "./assets";

const DAY = { sky: 1.05, ambient: 0.75, sun: 4.2 };
const GROUND = 160; // metres

export class Environment {
  private readonly sun = new THREE.DirectionalLight(0xffffff, DAY.sun);
  private readonly scene: THREE.Scene;
  private readonly ground: THREE.Mesh;
  private readonly brightness = uniform(1);
  private direction = new THREE.Vector3(0.5, 0.75, 0.45).normalize(); // towards the sun

  constructor(scene: THREE.Scene, { sky, light, grass }: Assets) {
    this.scene = scene;
    light.mapping = THREE.EquirectangularReflectionMapping;
    scene.environment = light;
    const picture = texture(sky, equirectUV(positionWorldDirection)).rgb;
    const horizon = color(0x9fb2c4);
    // under the horizon the photo is a mirror: a plain haze instead
    const visible = mix(horizon, picture, smoothstep(-0.01, 0.03, positionWorldDirection.y));
    scene.backgroundNode = visible.mul(this.brightness);

    this.sun.castShadow = true;
    this.sun.shadow.mapSize.set(4096, 4096);
    this.sun.shadow.autoUpdate = false; // nothing moves but the sun: see `refreshShadows`
    this.sun.shadow.radius = 2;

    const material = new THREE.MeshStandardNodeMaterial({ roughness: 1, transparent: true });
    const { r, g, b } = grass.neutral;
    const lawn = texture(grass.map, positionWorld.xz.div(grass.metres)).rgb;
    const large = texture(grass.map, positionWorld.xz.div(37)).g.mul(g).mul(0.5).add(0.5);
    material.colorNode = lawn
      .mul(vec3(r, g, b))
      .mul(large)
      .mul(color(0x57692f));
    // the lawn fades into the haze
    material.opacityNode = smoothstep(GROUND * 0.98, GROUND * 0.35, positionWorld.xz.length());
    this.ground = new THREE.Mesh(
      new THREE.CircleGeometry(GROUND, 64).rotateX(-Math.PI / 2),
      material,
    );
    this.ground.receiveShadow = true;
    scene.add(this.sun, this.sun.target, this.ground);
  }

  /** Fit the ground and the shadows to a model. */
  surround(box: THREE.Box3, ground: number) {
    const center = box.getCenter(new THREE.Vector3());
    const half = box.getSize(new THREE.Vector3()).length() * 0.75;
    this.ground.position.set(center.x, ground, center.z);
    this.ground.scale.setScalar(Math.max(1, half / 25));
    this.sun.target.position.copy(center);
    Object.assign(this.sun.shadow.camera, {
      left: -half,
      right: half,
      top: half,
      bottom: -half,
      near: 0.1,
      far: half * 6,
    });
    this.sun.shadow.camera.updateProjectionMatrix();
    this.sun.shadow.normalBias = half * 0.0012;
    this.sun.shadow.bias = -0.0002;
    this.place();
  }

  /** `azimuth`: degrees from the z axis pointing south, see `sunDirection`. */
  setSun(direction: THREE.Vector3) {
    this.direction = direction.clone();
    const up = direction.y;
    const day = THREE.MathUtils.smoothstep(up, -0.1, 0.22);
    this.sun.intensity = DAY.sun * THREE.MathUtils.smoothstep(up, 0, 0.18);
    this.sun.color
      .set(0xff9a50)
      .lerp(new THREE.Color(0xfff4e2), THREE.MathUtils.smoothstep(up, 0, 0.45));
    this.brightness.value = 0.03 + DAY.sky * day;
    this.scene.environmentIntensity = 0.04 + DAY.ambient * day;
    this.place();
  }

  refreshShadows() {
    this.sun.shadow.needsUpdate = true;
  }

  private place() {
    const { target, shadow } = this.sun;
    const distance = shadow.camera.right * 3;
    this.sun.position.copy(target.position).addScaledVector(this.direction, distance);
    this.refreshShadows();
  }
}

/** In the axes of the page: x to the east, -z to the north. All in degrees. */
export function sunDirection(azimuth: number, altitude: number, north: number) {
  const [turn, up] = [
    THREE.MathUtils.degToRad(azimuth + north),
    THREE.MathUtils.degToRad(altitude),
  ];
  return new THREE.Vector3(
    Math.sin(turn) * Math.cos(up),
    Math.sin(up),
    -Math.cos(turn) * Math.cos(up),
  );
}
