// The weather: clouds, fog, rain and snow, what falls and what stays on the surfaces.
import * as THREE from "three/webgpu";
import {
  attribute,
  cameraPosition,
  color,
  cos,
  densityFogFactor,
  float,
  fog,
  mix,
  normalWorldGeometry,
  positionGeometry,
  positionWorld,
  sin,
  smoothstep,
  step,
  uniform,
  vec3,
} from "three/tsl";
import type { Shelter } from "./shelter";

export const KINDS = ["clear", "cloudy", "fog", "rain", "snow"] as const;
export type Kind = (typeof KINDS)[number];

const DROPS = 9000;
const ROOM = new THREE.Vector3(26, 16, 26); // metres around the camera where they fall
const SPEED = { rain: 11, snow: 1.1 }; // metres per second

export class Weather {
  kind: Kind = "clear";
  /** From 0 to 1. */
  strength = 0.6;
  readonly clouds = uniform(0);
  readonly light = uniform(1); // of the drops: they are dark at night
  private readonly wet = uniform(0);
  private readonly white = uniform(0);
  private readonly mist = uniform(0);
  private readonly time = uniform(0);
  private readonly amount = uniform(0);
  private readonly scene: THREE.Scene;
  private readonly shelter: Shelter;
  private readonly rain: THREE.Mesh;
  private readonly snow: THREE.Mesh;

  constructor(scene: THREE.Scene, shelter: Shelter) {
    this.scene = scene;
    this.shelter = shelter;
    this.rain = this.falling("rain");
    this.snow = this.falling("snow");
    scene.add(this.rain, this.snow);
  }

  /** The colour of the air. */
  hazeOf(haze: THREE.Node<"vec3">) {
    this.scene.fogNode = fog(haze, densityFogFactor(this.mist));
  }

  set(kind: Kind, strength: number) {
    Object.assign(this, { kind, strength });
    const on = (kinds: Kind[]) => Number(kinds.includes(kind));
    const falls = on(["rain", "snow"]);
    this.clouds.value = kind === "clear" ? 0 : Math.min(1, 0.35 + strength + 0.3 * falls);
    this.wet.value = on(["rain"]) * Math.min(1, strength + 0.3);
    this.white.value = on(["snow"]) * strength;
    this.mist.value = 0.055 * on(["fog"]) * strength ** 1.5 + 0.008 * falls * strength;
    this.amount.value = strength;
    this.rain.visible = kind === "rain";
    this.snow.visible = kind === "snow";
  }

  /** Does something move? Then the view is drawn all the time. */
  get moving() {
    return this.rain.visible || this.snow.visible;
  }

  step(seconds: number) {
    this.time.value += seconds;
  }

  /** What the rain and the snow do to a surface. */
  weathered(albedo: THREE.Node<"vec3">, roughness: THREE.Node<"float">) {
    const up = normalWorldGeometry.y.abs();
    const open = this.shelter.open();
    const wet = open.mul(this.wet).mul(mix(0.5, 1, up));
    // snow holds where it is flat, and comes in patches when there is little
    const patches = sin(positionWorld.x.mul(1.7))
      .mul(cos(positionWorld.z.mul(1.3)))
      .mul(0.2);
    const depth = this.white.mul(patches.mul(this.white.oneMinus()).mul(3).add(1.5));
    const snow = open.mul(smoothstep(0.25, 0.7, up)).mul(smoothstep(0.1, 0.5, depth));
    return {
      albedo: mix(albedo.mul(wet.mul(-0.45).add(1)), vec3(0.86, 0.89, 0.93), snow),
      roughness: mix(mix(roughness, 0.12, wet.mul(up)), 0.95, snow),
    };
  }

  /** Thousands of small faces that fall around the camera, and start again from the top. */
  private falling(kind: "rain" | "snow") {
    const shape = new THREE.PlaneGeometry(1, 1);
    const geometry = new THREE.InstancedBufferGeometry();
    geometry.index = shape.index;
    geometry.setAttribute("position", shape.attributes.position);
    const seeds = Float32Array.from({ length: DROPS * 3 }, () => Math.random());
    geometry.setAttribute("seed", new THREE.InstancedBufferAttribute(seeds, 3));
    geometry.instanceCount = DROPS;
    const seed = attribute<"vec3">("seed", "vec3");
    const room = vec3(ROOM.x, ROOM.y, ROOM.z);
    const fall = vec3(0, this.time.mul(-SPEED[kind]).mul(seed.x.mul(0.3).add(0.85)), 0);
    const sway =
      kind === "snow"
        ? vec3(
            sin(this.time.add(seed.y.mul(40))),
            0,
            cos(this.time.mul(0.8).add(seed.z.mul(40))),
          ).mul(0.4)
        : vec3(0);
    // always in the room that goes with the camera
    const place = seed.mul(room).add(fall).add(sway).sub(cameraPosition).div(room).fract();
    const center = place.sub(0.5).mul(room).add(cameraPosition);
    const side = cameraPosition
      .sub(center)
      .cross(vec3(0, 1, 0))
      .normalize();
    const [wide, high] = kind === "rain" ? [0.008, 0.5] : [0.035, 0.035];
    const shown = step(seed.y.add(seed.z).fract(), this.amount.mul(0.9).add(0.1)).mul(
      this.shelter.open(center),
    );
    const corner = side
      .mul(positionGeometry.x.mul(wide))
      .add(vec3(0, positionGeometry.y.mul(high), 0))
      .mul(shown);
    const material = new THREE.MeshBasicNodeMaterial({
      transparent: true,
      depthWrite: false,
      side: THREE.DoubleSide,
      fog: false,
    });
    material.positionNode = center.add(corner);
    material.colorNode = color(kind === "rain" ? 0xb9c8d6 : 0xffffff).mul(this.light);
    const round = positionGeometry.xy.length().mul(2).smoothstep(1, 0.4);
    material.opacityNode = (kind === "rain" ? float(0.34) : round.mul(0.9)).mul(
      center.distance(cameraPosition).smoothstep(0.8, 3), // not in the eyes
    );
    const mesh = new THREE.Mesh(geometry, material);
    mesh.frustumCulled = false;
    mesh.visible = false;
    return mesh;
  }
}
