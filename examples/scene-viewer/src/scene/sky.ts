// The sky: a photo by day, stars by night, clouds in between.
import * as THREE from "three/webgpu";
import {
  color,
  equirectUV,
  float,
  mix,
  mx_noise_float,
  positionWorldDirection,
  smoothstep,
  texture,
  uniform,
  vec3,
} from "three/tsl";

const HAZE = 0x9fb2c4;
const CLOUDS = 0x8b959e;
const NIGHT = { low: 0x1b2740, high: 0x060a16 };

export class Sky {
  /** 1 by day. */
  readonly brightness = uniform(1);
  /** 1 when the stars are out. */
  readonly night = uniform(0);
  /** The colour of the air: what is far away fades into it. */
  readonly haze: THREE.Node<"vec3">;
  private readonly clouds: THREE.UniformNode<"float", number>;
  private readonly photo: THREE.Texture;

  constructor(photo: THREE.Texture, clouds: THREE.UniformNode<"float", number>) {
    this.clouds = clouds;
    const day = mix(color(HAZE), color(CLOUDS).mul(1.15), clouds).mul(this.brightness);
    this.haze = day.add(color(NIGHT.low).mul(this.night).mul(clouds.mul(0.5).oneMinus()));
    this.photo = photo;
  }

  background(): THREE.Node<"vec3"> {
    const way = positionWorldDirection;
    const day = texture(this.photo, equirectUV(way)).rgb;
    const billows = mx_noise_float(way.xz.div(way.y.max(0.05)).mul(1.6))
      .mul(0.12)
      .add(1);
    const covered = color(CLOUDS).mul(billows);
    const above = mix(day, covered, this.clouds).mul(this.brightness);
    const dark = mix(color(NIGHT.low), color(NIGHT.high), way.y.max(0).pow(0.5));
    const night = dark.add(this.stars()).mul(this.night).mul(this.clouds.oneMinus());
    // under the horizon the photo is a mirror: a plain haze instead
    return mix(this.haze, above.add(night), smoothstep(-0.01, 0.06, way.y));
  }

  /** One point of light in some of the cells of a grid around the camera. */
  private stars() {
    const place = positionWorldDirection.mul(190);
    const cell = place.floor();
    const chance = cell
      .dot(vec3(12.9898, 78.233, 37.719))
      .sin()
      .mul(43758.5453)
      .fract();
    const near = place.fract().sub(0.5).length().smoothstep(0.42, 0.05);
    const bright = chance.sub(0.988).div(0.012).max(0);
    return vec3(0.9, 0.95, 1).mul(near.mul(bright).mul(float(1.6)));
  }
}
