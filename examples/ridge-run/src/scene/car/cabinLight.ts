// The sun inside the car. The roof and the doors are not in the shadow map, which only
// holds what does not move: each point looks for itself whether it sees the sun through a
// window, so patches of light slide over the dashboard in the bends.
import * as THREE from "three/webgpu";
import { Fn, positionWorld, smoothstep, uniform, vec4 } from "three/tsl";
import type { Node } from "three/webgpu";
import { SUN } from "../sky";

// the openings, in the axes of the car: metres
const ROOF = { height: 1.215, half: 0.555, front: 0.13, back: -0.68 };
const DOOR = { side: 0.75, sill: 0.93 };
const NOSE = { z: 0.97, top: 0.87 };
const SOFT = 0.02;

const toCar = uniform(new THREE.Matrix4());
const sunHere = uniform(new THREE.Vector3(0, 1, 0));

/** Follow the car. */
export function aimCabinLight(car: THREE.Object3D) {
  car.updateWorldMatrix(true, false);
  toCar.value.copy(car.matrixWorld).invert();
  sunHere.value.copy(SUN).transformDirection(toCar.value);
}

/** 1 where the sun comes in, 0 in the shade. */
export function throughWindows(): Node<"float"> {
  const p = toCar.mul(vec4(positionWorld, 1)).xyz;
  const at = (t: Node<"float">) => p.add(sunHere.mul(t));
  const within = (v: Node<"float">, a: number, b: number) =>
    smoothstep(a - SOFT, a + SOFT, v).mul(smoothstep(b + SOFT, b - SOFT, v));

  const up = at(sunHere.y.max(0.01).reciprocal().mul(p.y.negate().add(ROOF.height)));
  const roof = within(up.x, -ROOF.half, ROOF.half).mul(within(up.z, ROOF.back, ROOF.front));

  const x = sunHere.x.abs().max(0.001).mul(sunHere.x.sign());
  const beside = at(x.sign().mul(DOOR.side).sub(p.x).div(x).max(0));
  const door = smoothstep(DOOR.sill + SOFT, DOOR.sill - SOFT, beside.y);

  const z = sunHere.z.abs().max(0.001).mul(sunHere.z.sign());
  const forward = at(z.sign().mul(NOSE.z).sub(p.z).div(z).max(0));
  const nose = smoothstep(NOSE.top + SOFT, NOSE.top - SOFT, forward.y).mul(
    smoothstep(1.05, 0.95, forward.x.abs()),
  );
  return roof.max(door).max(nose).oneMinus();
}

/** For the materials of the cabin: the usual shadow, and the car itself. */
export const cabinShadow = Fn(([shadow]: [Node<"vec3">]) => shadow.mul(throughWindows()));
