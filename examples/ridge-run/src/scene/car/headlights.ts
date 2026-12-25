// The headlights of the player: low beam under the eyes of the others, high beam far ahead.
// The light stops at the vehicles, without a shadow map: each point looks for itself whether
// one of the nearest is between the lamps and it.
import * as THREE from "three/webgpu";
import { Fn, mix, normalWorld, positionWorld, smoothstep, uniform, vec3, vec4 } from "three/tsl";
import type { Node } from "three/webgpu";
import type { Pose } from "../../sim/pose";
import { lamps } from "../daylight";

export type Beam = "off" | "low" | "high";
const NEXT: Record<Beam, Beam> = { off: "low", low: "high", high: "off" };

const LAMP = new THREE.Vector3(0, 0.75, 1.9); // between the two, in the axes of the car: metres
const STRENGTH = { off: 0, low: 3200, high: 6000 };
const DECAY = 1.3;
// what the eye stands: a white car near the lamps is not a sun
const BRIGHTEST = { road: 4.8, facing: 1.9 };
const CUT = [-0.004, -0.03]; // slope over which the low beam ends
const STRAY = 0.06; // what is left of it above
const FAR = 60; // metres: further, the shadow of a vehicle is not seen
const SOFT = 0.18; // metres

type Blocker = Pose & { tall: number };

export class Headlights {
  readonly light = new THREE.SpotLight(0xf2f6ff, 0, 200, 0.62, 0.8, DECAY);
  /** `null`: the low beam, when the lamps of the town are on. */
  private chosen: Beam | null = null;
  private readonly car: THREE.Object3D;
  private readonly toCar = uniform(new THREE.Matrix4());
  private readonly strength = uniform(0);
  private readonly high = uniform(0);
  private readonly blockers = [0, 1].map(() => uniform(new THREE.Vector4())); // x, z, half width, top

  constructor(car: THREE.Object3D) {
    this.car = car;
    this.light.position.copy(LAMP);
    this.light.target.position.set(0, 0.1, 22);
    this.light.shadow.camera.near = 0.01; // closer than this, three.js forgets the pattern
    Object.assign(this.light, { colorNode: Fn(() => vec3(this.pattern())) }); // not in the types yet
    car.add(this.light, this.light.target);
  }

  get beam(): Beam {
    return this.chosen ?? (lamps.value > 0 ? "low" : "off");
  }

  /** Off, low, high. */
  next(): Beam {
    return (this.chosen = NEXT[this.beam]);
  }

  automatic() {
    this.chosen = null;
  }

  update(others: Blocker[]) {
    // not counted by day: even off, it takes 17% of a frame on a phone. At night it stays, as
    // the GPU prepares its work again when the number of lights changes
    this.light.visible = this.beam !== "off" || lamps.value > 0;
    this.light.intensity = this.strength.value = STRENGTH[this.beam];
    this.high.value = this.beam === "high" ? 1 : 0;
    this.car.updateWorldMatrix(true, false);
    this.toCar.value.copy(this.car.matrixWorld).invert();
    const ahead = others
      .map((v) => ({ ...v, at: new THREE.Vector3(v.x, v.y, v.z).applyMatrix4(this.toCar.value) }))
      .filter(({ at }) => at.z > 3 && at.z < FAR && Math.abs(at.x) < at.z)
      .sort((a, b) => a.at.z - b.at.z);
    this.blockers.forEach(({ value }, i) => {
      const v = ahead[i];
      if (!v) return void value.set(0, 1e4, 0, 0);
      const turned = v.yaw - this.car.rotation.y;
      const half = 0.8 * Math.abs(Math.cos(turned)) + 1.9 * Math.abs(Math.sin(turned));
      value.set(v.at.x, v.at.z, half, v.at.y + v.tall);
    });
  }

  /** What to keep of the cone of light at each point. */
  private pattern(): Node<"float"> {
    const to = this.toCar.mul(vec4(positionWorld, 1)).xyz.sub(vec3(LAMP.x, LAMP.y, LAMP.z));
    const slope = to.y.div(to.z.max(0.1));
    const low = smoothstep(CUT[0], CUT[1], slope).max(STRAY);

    // three.js gives `strength / distance ^ DECAY`, times the angle: hold it to what is bearable
    const world = positionWorld.sub(this.lampInWorld());
    const facing = normalWorld.dot(world.normalize().negate()).max(0.001);
    const received = this.strength.div(to.length().max(1).pow(DECAY)).mul(facing);
    const brightest = mix(BRIGHTEST.road, BRIGHTEST.facing, facing.sqrt());
    const bearable = received.div(brightest).pow(2).add(1).sqrt().reciprocal();

    const free = this.blockers.map((v) => this.passes(to, v)).reduce((all, one) => all.mul(one));
    const outside = smoothstep(0.5, 1.2, to.z); // not on the nose of the car itself
    return mix(low, 1, this.high).mul(bearable).mul(free).mul(outside);
  }

  private lampInWorld() {
    return uniform(new THREE.Vector3()).onRenderUpdate((_, self) => {
      self.value.copy(LAMP).applyMatrix4(this.car.matrixWorld);
    });
  }

  /** 0 behind the vehicle `v`, 1 elsewhere. */
  private passes(to: Node<"vec3">, v: Node<"vec4">): Node<"float"> {
    const depth = v.y.sub(LAMP.z);
    const there = to.mul(depth.div(to.z.max(0.1))); // where the ray crosses the vehicle
    const beside = smoothstep(v.z.add(SOFT), v.z.sub(SOFT), there.x.add(LAMP.x).sub(v.x).abs());
    const under = smoothstep(v.w.add(SOFT), v.w.sub(SOFT), there.y.add(LAMP.y));
    const behind = smoothstep(depth, depth.add(0.6), to.z);
    return beside.mul(under).mul(behind).oneMinus();
  }
}
