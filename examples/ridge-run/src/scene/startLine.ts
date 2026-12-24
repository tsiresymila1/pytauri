// The gate over the start line.
import * as THREE from "three/webgpu";
import { RAIL, type Track } from "../sim/track";

export function buildStartLine({ road, tangent }: Track) {
  const group = new THREE.Group();
  const post = new THREE.MeshStandardNodeMaterial({ color: 0x1f7a78, roughness: 0.6 });
  const cloth = new THREE.MeshStandardNodeMaterial({ color: 0xe9e2d2, roughness: 0.9 });
  for (const side of [-1, 1]) {
    const pole = new THREE.Mesh(new THREE.BoxGeometry(0.35, 7, 0.35), post);
    pole.position.set(side * (RAIL + 0.5), 3, 0);
    group.add(pole);
  }
  const banner = new THREE.Mesh(new THREE.BoxGeometry(RAIL * 2 + 1.4, 1.1, 0.15), cloth);
  banner.position.y = 6;
  const stripe = new THREE.Mesh(new THREE.BoxGeometry(RAIL * 2 + 1.5, 0.3, 0.2), post);
  stripe.position.y = 6;
  group.add(banner, stripe);
  group.position.set(road[0], road[1], road[2]);
  group.rotation.y = Math.atan2(tangent[0], tangent[2]);
  group.traverse((o) => (o.castShadow = true));
  return group;
}
