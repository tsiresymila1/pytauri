// A mirror laid over the picture, on the right: from the seat of the driver, the one of the
// right door is too far to be read.
import { mix, screenSize, screenUV, smoothstep, uniform, vec2, vec3 } from "three/tsl";
import type { Node } from "three/webgpu";
import type { Mirrors } from "./car/mirrors";

// in heights of the screen, smaller when it is narrow; under the mirror of the windscreen
const SIZE = [0.44, 0.2];
const MARGIN = [0.035, 0.4]; // from the right, from the top
const ROUND = 0.035;
const FRAME = 0.006;
const FULL = 1.5; // width over height of a screen where it has its whole size

export class MirrorOverlay {
  private readonly shown = uniform(0);
  private readonly mirrors: Mirrors;

  constructor(mirrors: Mirrors) {
    this.mirrors = mirrors;
  }

  show(visible: boolean) {
    this.shown.value = visible ? 1 : 0;
  }

  over(picture: Node<"vec3">): Node<"vec3"> {
    const ratio = screenSize.x.div(screenSize.y);
    const scale = ratio.div(FULL).min(1);
    // measured from the middle of the mirror, as if it had its whole size
    const middle = vec2(ratio.div(scale).sub(MARGIN[0] + SIZE[0] / 2), SIZE[1] / 2);
    const place = vec2(screenUV.x.mul(ratio), screenUV.y.sub(MARGIN[1])).div(scale);
    const from = place.sub(middle);
    const half = vec2(SIZE[0] / 2, SIZE[1] / 2);
    const edge = from.abs().sub(half).add(ROUND).max(0).length().sub(ROUND);
    const inside = (far: number) => smoothstep(far + 0.0015, far, edge);
    const at = from.div(vec2(SIZE[0], SIZE[1]));
    const seen = this.mirrors.reflection("right", vec2(at.x.add(0.5), at.y.negate().add(0.5)));
    const framed = mix(vec3(0.012), seen, inside(-FRAME));
    return mix(picture, framed, inside(0).mul(this.shown));
  }
}
