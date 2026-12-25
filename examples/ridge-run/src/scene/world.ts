// Everything around the car, built once per road.
import * as THREE from "three/webgpu";
import type { Lights } from "../sim/lights";
import type { Track } from "../sim/track";
import type { Assets } from "./assets";
import { Forest } from "./forest/forest";
import { Grass } from "./ground/grass";
import { buildRoad } from "./ground/road";
import { buildTerrain } from "./ground/terrain";
import { terrainMaterial } from "./ground/terrainMaterial";
import { buildRails } from "./rails";
import { buildStartLine } from "./startLine";
import { buildHouses } from "./town/houses";
import { buildSigns } from "./town/signs";
import { buildStreetLamps } from "./town/streetLamps";
import { TrafficLights } from "./town/trafficLights";

export class World {
  readonly group = new THREE.Group();
  private readonly forest: Forest;
  private readonly grass: Grass;
  private lights: TrafficLights | null = null;

  constructor(track: Track, assets: Assets, renderer: THREE.WebGPURenderer) {
    this.forest = new Forest(track, assets, renderer);
    this.grass = new Grass(track);
    this.group.add(
      ...buildTerrain(track, terrainMaterial(assets)),
      buildRoad(track, assets),
      ...buildRails(track, assets),
      buildStartLine(track),
      this.grass.group,
      ...buildHouses(track.town, assets),
      ...buildStreetLamps(track),
      ...buildSigns(track),
      this.forest.group,
    );
    this.group.traverse((o) => {
      o.matrixAutoUpdate = false; // nothing here moves
      o.updateMatrix();
    });
    this.group.updateMatrixWorld(true);
    this.group.matrixWorldAutoUpdate = false; // a thousand objects to walk through otherwise
  }

  /** Show the lights of a new race. */
  setLights(track: Track, lights: Lights) {
    if (this.lights) this.group.remove(...this.lights.meshes);
    this.lights = new TrafficLights(track, lights);
    this.group.add(...this.lights.meshes);
    this.group.updateMatrixWorld(true);
  }

  update(camera: THREE.Camera) {
    this.lights?.update();
    this.forest.update(camera.position);
    this.grass.update(camera.position);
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
