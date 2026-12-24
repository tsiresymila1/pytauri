// A mirror laid over the picture, on the right: from the seat of the driver, the one of the
// right door is too far to be read.
import { mix, screenSize, screenUV, smoothstep, uniform, vec2, vec3 } from "three/tsl";
import type { Node } from "three/webgpu";
import type { Mirrors } from "./car/mirrors";

// in heights of the screen; under the mirror of the windscreen
const SIZE = [0.44, 0.2];
const MARGIN = [0.035, 0.4]; // from the right, from the top
const ROUND = 0.035;
const FRAME = 0.006;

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
    const half = vec2(SIZE[0] / 2, SIZE[1] / 2);
    const ratio = screenSize.x.div(screenSize.y);
    const place = vec2(screenUV.x.mul(ratio), screenUV.y);
    const middle = vec2(ratio.sub(MARGIN[0] + SIZE[0] / 2), MARGIN[1] + SIZE[1] / 2);
    const from = place.sub(middle);
    const edge = from.abs().sub(half).add(ROUND).max(0).length().sub(ROUND);
    const inside = (far: number) => smoothstep(far + 0.0015, far, edge);
    const at = from.div(vec2(...(SIZE as [number, number])));
    const seen = this.mirrors.reflection("right", vec2(at.x.add(0.5), at.y.negate().add(0.5)));
    const framed = mix(vec3(0.012), seen, inside(-FRAME));
    return mix(picture, framed, inside(0).mul(this.shown));
  }
}
