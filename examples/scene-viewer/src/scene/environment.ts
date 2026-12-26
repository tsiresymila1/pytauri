// The place: sky, ground, weather, and the sun where Python says it is. The moon at night.
import * as THREE from "three/webgpu";
import {
  color,
  float,
  positionGeometry,
  positionWorld,
  mix,
  mx_noise_float,
  smoothstep,
  texture,
  uniform,
  vec3,
} from "three/tsl";
import type { Assets } from "./assets";
import { Lamps } from "./lamps";
import { Shelter } from "./shelter";
import { Sky } from "./sky";
import { type Kind, Weather } from "./weather";

const DAY = { sky: 1.05, ambient: 0.62, sun: 4.6, bounce: 3 };
const MOON = { light: 0.4, ambient: 0.06, way: new THREE.Vector3(-0.45, 0.75, 0.5).normalize() };
export const GROUNDS = ["grass", "sand"] as const;
export type Ground = (typeof GROUNDS)[number];
const GROUND = 160; // metres

export class Environment {
  readonly shelter = new Shelter();
  readonly lamps = new Lamps();
  readonly weather: Weather;
  readonly ground: THREE.Mesh;
  /** 0: a lawn, 1: sand. */
  private readonly sand = uniform(0);
  /** 0 by day, 1 at night. */
  night = 0;
  /** The sun, the moon or the clouds changed. */
  onLight = () => {};
  private readonly sky: Sky;
  private readonly sun = new THREE.DirectionalLight(0xffffff, DAY.sun);
  /** The light that the ground sends up: a wall in the shade is not blue. */
  private readonly bounce = new THREE.HemisphereLight(0x000000, 0xffffff, 0);
  private readonly scene: THREE.Scene;
  private kept = { kind: "clear" as Kind, strength: 0 };
  private direction = new THREE.Vector3(0.5, 0.75, 0.45).normalize(); // towards the sun

  constructor(scene: THREE.Scene, { sky, light, grass }: Assets) {
    this.scene = scene;
    light.mapping = THREE.EquirectangularReflectionMapping;
    scene.environment = light;
    this.weather = new Weather(scene, this.shelter);
    this.sky = new Sky(sky, this.weather.clouds);
    this.weather.hazeOf(this.sky.haze);
    scene.backgroundNode = this.sky.background();

    this.sun.castShadow = true;
    this.sun.shadow.mapSize.set(4096, 4096);
    this.sun.shadow.autoUpdate = false; // nothing moves but the sun: see `refreshShadows`
    this.sun.shadow.radius = 2;

    this.ground = new THREE.Mesh(
      new THREE.CircleGeometry(GROUND, 64).rotateX(-Math.PI / 2),
      this.lawn(grass),
    );
    this.ground.receiveShadow = true;
    scene.add(this.sun, this.sun.target, this.ground, this.bounce);
  }

  /** Fit the ground and the shadows to a model. */
  surround(box: THREE.Box3, ground: number) {
    const center = box.getCenter(new THREE.Vector3());
    const half = box.getSize(new THREE.Vector3()).length() * 0.9;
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

  /** Towards the sun. */
  get towardsSun(): THREE.Vector3 {
    return this.direction.clone();
  }

  /** `direction`: see `sunDirection`. */
  setSun(direction: THREE.Vector3) {
    this.direction = direction.clone();
    this.place();
  }

  setWeather(...weather: Parameters<Weather["set"]>) {
    this.weather.set(...weather);
    this.place();
  }

  /** What the weather, a roof and the lamps do to a material. */
  surface(own: THREE.Node<"vec3">, rough: number, material: THREE.MeshStandardNodeMaterial) {
    material.aoNode = this.shelter.sky();
    return this.weather.weathered(own, float(rough));
  }

  get around(): Ground {
    return this.sand.value ? "sand" : "grass";
  }

  set around(ground: Ground) {
    this.sand.value = Number(ground === "sand");
  }

  /** White around the building, for drawings: no sky, no lawn, no weather. */
  paper(on: boolean) {
    this.scene.backgroundNode = on ? vec3(80) : this.sky.background(); // white, past the film curve
    this.ground.visible = !on;
    const { weather } = this;
    if (on) this.kept = { kind: weather.kind, strength: weather.strength };
    this.setWeather(on ? "clear" : this.kept.kind, on ? 0 : this.kept.strength);
  }

  refreshShadows() {
    this.sun.shadow.needsUpdate = true;
  }

  private place() {
    const { smoothstep: ease } = THREE.MathUtils;
    const up = this.direction.y;
    const clouds = this.weather.clouds.value;
    const day = ease(up, -0.12, 0.22);
    this.night = 1 - ease(up, -0.16, 0.02);
    const byMoon = up < -0.05;
    this.sun.intensity = byMoon
      ? MOON.light * ease(-up, 0.05, 0.2) * (1 - 0.8 * clouds)
      : DAY.sun * ease(up, 0, 0.18) * (1 - 0.93 * clouds);
    if (byMoon) this.sun.color.set(0x9db8ee);
    else this.sun.color.set(0xff9a50).lerp(new THREE.Color(0xfff4e2), ease(up, -0.06, 0.24));
    this.bounce.intensity = byMoon ? 0 : DAY.bounce * day * ease(up, 0, 0.3) * (1 - 0.7 * clouds);
    this.bounce.groundColor.copy(this.sun.color).lerp(new THREE.Color(0xe8d8c4), 0.6);
    this.sky.brightness.value = 0.012 + DAY.sky * day * (1 - 0.12 * clouds);
    this.sky.night.value = this.night;
    this.weather.light.value = 0.25 + 0.75 * day;
    this.scene.environmentIntensity =
      MOON.ambient * this.night + DAY.ambient * day * (1 + 0.25 * clouds);
    const { target, shadow } = this.sun;
    const way = byMoon ? MOON.way : this.direction;
    this.sun.position.copy(target.position).addScaledVector(way, shadow.camera.right * 3);
    this.refreshShadows();
    this.onLight();
  }

  private lawn(grass: Assets["grass"]) {
    const material = new THREE.MeshStandardNodeMaterial({ transparent: true });
    const { r, g, b } = grass.neutral;
    const near = texture(grass.map, positionWorld.xz.div(grass.metres)).rgb;
    const large = texture(grass.map, positionWorld.xz.div(37)).g.mul(g).mul(0.5).add(0.5);
    const green = near
      .mul(vec3(r, g, b))
      .mul(large)
      .mul(color(0x57692f));
    // low dunes, that are only drawn
    const { x, z } = positionWorld;
    const dunes = mx_noise_float(vec3(x.div(23), z.div(9), 0))
      .mul(0.07)
      .add(1);
    const grains = mx_noise_float(vec3(x.mul(14), z.mul(14), 0))
      .mul(0.03)
      .add(1);
    const sand = color(0xd9c09a).mul(dunes).mul(grains);
    const { albedo, roughness } = this.weather.weathered(mix(green, sand, this.sand), float(1));
    material.colorNode = albedo;
    material.roughnessNode = roughness.max(0.55); // a lawn does not become a mirror
    material.aoNode = this.shelter.sky();
    material.emissiveNode = albedo.mul(this.lamps.light());
    // the lawn fades into the haze
    material.opacityNode = smoothstep(GROUND * 0.98, GROUND * 0.35, positionGeometry.xz.length());
    return material;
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
