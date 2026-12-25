// How a picture is made. While something moves: shapes, corners that get little light, then
// the colours. Once all is still, the same picture is refined: the light that bounces from
// one surface to another, and reflections, averaged over many slightly shifted pictures.
import * as THREE from "three/webgpu";
import {
  builtinAOContext,
  diffuseColor,
  float,
  metalness,
  mix,
  mrt,
  normalView,
  pass,
  roughness,
  screenUV,
  texture,
  uniform,
  vec2,
  vec4,
} from "three/tsl";
import { ao } from "three/addons/tsl/display/GTAONode.js";
import { ssgi } from "three/addons/tsl/display/SSGINode.js";
import { ssr } from "three/addons/tsl/display/SSRNode.js";

const REACH = 0.7; // metres: how far a corner darkens the walls
const PICTURES = 40; // averaged; more changes nothing that can be seen
const BOUNCE = 7; // how much light surfaces send to each other
const MOST = 1; // of that light in one picture: a lamp nearby would leave white grains
const HALF = 0.5; // of the size of the picture: the average makes it sharp again
const GLOSS = 0.45; // rougher than this, a surface reflects no shapes

export class Picture {
  private readonly renderer: THREE.WebGPURenderer;
  private readonly fast: THREE.RenderPipeline;
  private readonly shown: THREE.RenderPipeline;
  private readonly plain: THREE.QuadMesh;
  private readonly fine: THREE.QuadMesh;
  private readonly share = uniform(1);
  private readonly before = texture(new THREE.Texture());
  private readonly sum = texture(new THREE.Texture());
  private targets = [0, 1].map(() => new THREE.RenderTarget(1, 1, { type: THREE.HalfFloatType }));
  private readonly corners: ReturnType<typeof ao>;
  private readonly passes: THREE.PassNode[];
  private scale = 1;
  private count = 0;

  constructor(renderer: THREE.WebGPURenderer, scene: THREE.Scene, camera: THREE.PerspectiveCamera) {
    this.renderer = renderer;
    const shapes = pass(scene, camera);
    shapes.transparent = false;
    shapes.setMRT(
      mrt({ output: normalView, color: diffuseColor, shine: vec2(metalness, roughness) }),
    );
    const [normal, depth] = [shapes.getTextureNode(), shapes.getTextureNode("depth")];
    const corners = ao(depth, normal, camera);
    corners.radius.value = REACH;
    corners.samples.value = 8; // twice as fast as 16, and hardly another picture
    this.corners = corners;
    const drawn = pass(scene, camera, { samples: 4 });
    drawn.contextNode = builtinAOContext(corners.getTextureNode().sample(screenUV).r);
    this.passes = [shapes, drawn];
    this.vary(corners);
    this.sharpen(1);
    this.fast = new THREE.RenderPipeline(renderer);
    this.fast.outputNode = drawn;

    const beauty = drawn.getTextureNode();
    const bounce = ssgi(beauty, depth, normal, camera);
    bounce.sliceCount.value = 1; // many pictures make up for it
    bounce.stepCount.value = 6;
    bounce.resolutionScale = HALF;
    bounce.radius.value = 8;
    bounce.giIntensity.value = BOUNCE;
    this.vary(bounce);
    const shine = shapes.getTextureNode("shine");
    const mirror = ssr(beauty, depth, normal as unknown as THREE.Node<"vec3">, {
      metalnessNode: shine.r,
      roughnessNode: shine.g,
      reflectNonMetals: true,
      camera,
    });
    mirror.maxDistance.value = 12;
    mirror.resolutionScale = HALF;
    const lit = beauty.rgb.add(
      shapes.getTextureNode("color").rgb.mul(bounce.getGINode().rgb.min(MOST)),
    );
    // plastic, stone and varnish reflect a little, metals nearly all
    const amount = mix(float(0.16), 0.85, shine.r).mul(shine.g.smoothstep(GLOSS, 0.05));
    const refined = lit.mul(mirror.a.mul(amount).oneMinus()).add(mirror.rgb.mul(amount));

    this.plain = quad(vec4(beauty.rgb, 1));
    this.fine = quad(vec4(mix(this.before.rgb, refined, this.share), 1));
    this.shown = new THREE.RenderPipeline(renderer);
    this.shown.outputNode = this.sum;
  }

  /** Can it be refined further? */
  get unfinished() {
    return this.count < PICTURES;
  }

  /** The picture as it is now, at once. `scale`: of its size, less than 1 to go faster. */
  draw(scale = 1) {
    this.count = 0;
    if (scale !== this.scale) this.sharpen(scale);
    this.fast.render();
  }

  /** Another picture begins: what follows is not averaged with what was there. */
  restart() {
    this.count = 0;
  }

  /** One more picture in the average. `shift` moves the camera by a part of a pixel. */
  refine(shift: (x: number, y: number) => void) {
    const size = this.renderer.getDrawingBufferSize(new THREE.Vector2());
    for (const target of this.targets) target.setSize(size.x, size.y);
    if (this.scale !== 1) this.sharpen(1);
    if (this.count === 0) this.into(this.plain);
    this.count++;
    shift(halton(this.count, 2) - 0.5, halton(this.count, 3) - 0.5);
    this.share.value = 1 / (this.count + 0.25); // what was there first fades away
    this.into(this.fine);
    shift(0, 0);
    this.shown.render();
  }

  /** Another grain in each picture that is averaged, so that none is left. The effect only has
   * twelve of them: its own numbers are replaced. While something moves, always the same one,
   * or the picture trembles. */
  private vary(effect: object) {
    const { _temporalDirection: turn, _temporalOffset: offset } = effect as Record<
      string,
      { value: number }
    >;
    const own = (base: number) => ({ get: () => halton(this.count, base), set: () => {} });
    Object.defineProperty(turn, "value", own(5));
    Object.defineProperty(offset, "value", own(7));
  }

  private sharpen(scale: number) {
    this.scale = scale;
    for (const own of this.passes) own.setResolutionScale(scale);
    this.corners.resolutionScale = scale * HALF;
  }

  private into(mesh: THREE.QuadMesh) {
    const [last, next] = this.targets;
    this.before.value = last.texture;
    this.renderer.setRenderTarget(next);
    mesh.render(this.renderer);
    this.renderer.setRenderTarget(null);
    this.sum.value = next.texture;
    this.targets = [next, last];
  }
}

function quad(node: THREE.Node) {
  const material = new THREE.NodeMaterial();
  material.fragmentNode = node;
  return new THREE.QuadMesh(material);
}

/** Numbers between 0 and 1 that fill the space evenly. */
function halton(index: number, base: number) {
  let [result, part] = [0, 1];
  for (let i = index; i > 0; i = Math.floor(i / base)) {
    part /= base;
    result += part * (i % base);
  }
  return result;
}
