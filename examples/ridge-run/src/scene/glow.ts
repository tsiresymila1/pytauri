// The halo around the lamps and the reflections of the sun, in two small extra passes: the
// bloom of three.js needs a dozen, which took half of the time of a frame.
import * as THREE from "three/webgpu";
import { luminance, rtt, screenUV, smoothstep, vec2, vec3 } from "three/tsl";
import type { Node, TextureNode } from "three/webgpu";

const SIZE = [320, 180] as const; // pixels of the picture of the bright parts
const THRESHOLD = 1; // what is brighter than white
const RINGS = [0.006, 0.016, 0.034, 0.062]; // radii, in heights of the screen
const TAPS = 8; // on each ring

/** What to add to `picture`. */
export function glow(picture: TextureNode, strength: number): Node<"vec3"> {
  const bright = rtt(brightParts(picture), SIZE[0], SIZE[1], { type: THREE.HalfFloatType });
  const ratio = SIZE[1] / SIZE[0];
  let sum: Node<"vec3"> = vec3(0);
  RINGS.forEach((radius, ring) => {
    for (let tap = 0; tap < TAPS; tap++) {
      const angle = ((tap + ring * 0.5) / TAPS) * Math.PI * 2;
      const offset = vec2(Math.cos(angle) * radius * ratio, Math.sin(angle) * radius);
      sum = sum.add(bright.sample(screenUV.add(offset)).rgb.div(ring + 1)); // fades outwards
    }
  });
  // blurred in the small picture too: the large one only reads it once
  return rtt(sum.div(TAPS), SIZE[0], SIZE[1], { type: THREE.HalfFloatType }).rgb.mul(strength);
}

/** Four readings for each pixel, so that small lamps do not flicker. */
function brightParts(picture: TextureNode) {
  const [dx, dy] = [0.25 / SIZE[0], 0.25 / SIZE[1]];
  const corners = [
    [-dx, -dy],
    [dx, -dy],
    [-dx, dy],
    [dx, dy],
  ];
  return corners
    .map(([x, y]) => {
      const color = picture.sample(screenUV.add(vec2(x, y))).rgb.min(vec3(12));
      return color.mul(smoothstep(THRESHOLD, THRESHOLD + 0.8, luminance(color)));
    })
    .reduce((all, one) => all.add(one))
    .div(4);
}
