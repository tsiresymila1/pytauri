// Everything around the car, built once per road.
import * as THREE from "three/webgpu";
import type { Track } from "../sim/track";
import { buildRails } from "./rails";
import { buildRoad } from "./road";
import { buildStartLine } from "./startLine";
import { buildTerrain } from "./terrain";
import { buildTrees } from "./trees";

export function buildWorld(track: Track): THREE.Group {
  const world = new THREE.Group();
  world.add(
    buildTerrain(track),
    buildRoad(track),
    buildRails(track),
    buildStartLine(track),
    ...buildTrees(track),
  );
  world.traverse((o) => {
    o.matrixAutoUpdate = false; // nothing here moves
    o.updateMatrix();
  });
  return world;
}

/** Free the GPU memory of a road that is replaced. */
export function disposeWorld(world: THREE.Group) {
  world.traverse((o) => {
    if (!(o instanceof THREE.Mesh)) return;
    o.geometry.dispose();
    (o.material as THREE.Material).dispose();
    if (o instanceof THREE.InstancedMesh) o.dispose();
  });
}
