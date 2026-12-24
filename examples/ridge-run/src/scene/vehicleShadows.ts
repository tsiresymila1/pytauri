// The shadows of the vehicles, drawn on the road by a small shader. The shadow map of the
// sun only holds what does not move, so it is not drawn again at each frame.
import * as THREE from "three/webgpu";
import { attribute, positionGeometry, smoothstep, uniform, vec2 } from "three/tsl";
import { SUN } from "./sky";

const MAX = 64;
const REACH = 5; // metres from the middle of a vehicle to the edge of its card
const BOTTOM = 0.28; // of the height of a vehicle
const SLICES = 7; // the vehicle, cut in height: each slice falls a little further

export type Caster = {
  x: number;
  y: number;
  z: number;
  yaw: number;
  pitch: number;
  tall: number;
  axle: number;
};

/** 0 at night: no sun. */
export const sunlight = uniform(1);

export class VehicleShadows {
  readonly mesh: THREE.InstancedMesh;
  private readonly fall: THREE.InstancedBufferAttribute; // where the top falls, in the axes of the vehicle; then its axles
  private readonly place = new THREE.Object3D();

  constructor() {
    const card = new THREE.PlaneGeometry(REACH * 2, REACH * 2).rotateX(-Math.PI / 2);
    this.fall = new THREE.InstancedBufferAttribute(new Float32Array(MAX * 3), 3);
    card.setAttribute("fall", this.fall);
    this.mesh = new THREE.InstancedMesh(card, shadowMaterial(), MAX);
    this.mesh.frustumCulled = false; // they are all over the road
    this.place.rotation.order = "YXZ";
  }

  update(vehicles: Caster[]) {
    vehicles.slice(0, MAX).forEach(({ x, y, z, yaw, pitch, tall, axle }, i) => {
      this.place.position.set(x, y + 0.02, z);
      this.place.rotation.set(pitch, yaw, 0);
      this.place.updateMatrix();
      this.mesh.setMatrixAt(i, this.place.matrix);
      const [fx, fz] = [(-SUN.x / SUN.y) * tall, (-SUN.z / SUN.y) * tall];
      this.fall.setXYZ(
        i,
        fx * Math.cos(yaw) - fz * Math.sin(yaw),
        fx * Math.sin(yaw) + fz * Math.cos(yaw),
        axle,
      );
    });
    this.mesh.count = Math.min(MAX, vehicles.length);
    this.mesh.instanceMatrix.needsUpdate = this.fall.needsUpdate = true;
  }
}

function shadowMaterial() {
  const at = positionGeometry.xz;
  const cast = attribute<"vec3">("fall", "vec3");
  const fall = cast.xy;
  /** Darkness of a rounded rectangle; `soft`: metres to fade. */
  const slab = (middle: typeof at, half: [number, number], soft: number) =>
    smoothstep(
      soft,
      0,
      at
        .sub(middle)
        .abs()
        .sub(vec2(...half))
        .max(0)
        .length(),
    );
  const sun = Array.from({ length: SLICES }, (_, i) => {
    // from the bottom of the body, which is not on the road, to the roof, which is smaller
    const up = BOTTOM + ((1 - BOTTOM) * i) / (SLICES - 1);
    return slab(fall.mul(up), [0.72 - 0.25 * up, 1.85 - 1.0 * up], 0.3 + 0.35 * up);
  }).reduce((all, one) => all.max(one));
  const sky = slab(vec2(0, 0), [0.62, 1.3], 0.34).mul(0.8); // under it, no light from the sky either
  // each tyre is black where it touches the road: without it, a car seems to float
  const toTyre = at.abs().sub(vec2(0.82, cast.z)).abs().sub(vec2(0.1, 0.07)).max(0).length();
  const tyres = smoothstep(0.17, 0, toTyre).mul(0.92);
  const material = new THREE.MeshBasicNodeMaterial({
    color: 0x05070a,
    transparent: true,
    depthWrite: false,
  });
  material.opacityNode = sun.mul(0.55).mul(sunlight).max(sky).max(tyres);
  return material;
}
