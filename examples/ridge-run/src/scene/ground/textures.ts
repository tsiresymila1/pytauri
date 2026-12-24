// Small shader helpers shared by the ground and the road.
import type * as THREE from "three/webgpu";
import { normalLocal, texture, transformNormalToView, vec2, vec3 } from "three/tsl";
import type { Node } from "three/webgpu";

/** A normal map read as bumps on a surface that is roughly level. */
export const bumps = (map: THREE.Texture, uv: Node<"vec2">) => {
  const t = texture(map, uv).xy.mul(2).sub(1);
  return vec2(t.x, t.y.negate());
};

export const bumpyNormal = (bump: Node<"vec2">) =>
  transformNormalToView(normalLocal.add(vec3(bump.x, 0, bump.y)).normalize());
