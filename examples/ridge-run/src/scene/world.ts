// Everything around the car, built once per road.
import * as THREE from "three/webgpu";
import type { Track } from "../sim/track";
import type { Assets } from "./assets";
import { Forest } from "./forest/forest";
import { buildGrass } from "./ground/grass";
import { buildRoad } from "./ground/road";
import { buildTerrain } from "./ground/terrain";
import { terrainMaterial } from "./ground/terrainMaterial";
import { buildRails } from "./rails";
import { buildStartLine } from "./startLine";

export class World {
  readonly group = new THREE.Group();
  private readonly forest: Forest;

  constructor(track: Track, assets: Assets) {
    this.forest = new Forest(track, assets);
    this.group.add(
      ...buildTerrain(track, terrainMaterial(assets)),
      buildRoad(track, assets),
      ...buildRails(track, assets),
      buildStartLine(track),
      buildGrass(track),
      this.forest.group,
    );
    this.group.traverse((o) => {
      o.matrixAutoUpdate = false; // nothing here moves
      o.updateMatrix();
    });
  }

  update(camera: THREE.Camera) {
    this.forest.update(camera.position);
  }

  /** Free the GPU memory of a road that is replaced. */
  dispose() {
    this.group.traverse((o) => {
      if (!(o instanceof THREE.Mesh)) return;
      o.geometry.dispose();
      (o.material as THREE.Material).dispose();
      if (o instanceof THREE.InstancedMesh) o.dispose();
    });
  }
}
