// Everything that is seen, moved to where the simulation says.
import type * as THREE from "three/webgpu";
import type { Race } from "../game/race";
import type { Track } from "../sim/track";
import type { Assets } from "./assets";
import { BUDGET } from "./budget";
import { Cameras, type ViewName } from "./cameras";
import { Cars } from "./car/cars";
import { aimSun, forgetShadows } from "./sky";
import { TrafficCars } from "./traffic/trafficCars";
import { VehicleShadows } from "./vehicleShadows";
import type { View } from "./view";
import { LookAround } from "./lookAround";
import { World } from "./world";

const SIZES = { saloon: { tall: 1.25, axle: 1.32 }, van: { tall: 2.05, axle: 1.5 } }; // metres

export class Stage {
  private readonly view: View;
  private readonly assets: Assets;
  readonly cars: Cars;
  private readonly traffic: TrafficCars;
  readonly lookAround: LookAround;
  private readonly cameras: Cameras;
  private readonly shadows = new VehicleShadows();
  /** Whether the best lap is driven again beside the player. */
  ghost = false;
  private world: World | null = null;

  constructor(view: View, assets: Assets) {
    this.view = view;
    this.assets = assets;
    this.cars = new Cars(view.scene, assets, view.mirrors);
    this.traffic = new TrafficCars(assets.traffic);
    this.lookAround = new LookAround(view.renderer.domElement);
    this.cameras = new Cameras(view.camera, this.lookAround);
    view.scene.add(this.traffic.group, this.shadows.mesh);
  }

  /** Another road, in place of the current one. */
  setRoad(track: Track) {
    const world = new World(track, this.assets, this.view.renderer);
    if (this.world) {
      this.view.scene.remove(this.world.group);
      this.world.dispose();
    }
    this.world = world;
    this.view.scene.add(world.group);
    this.cars.setTrack(track);
    forgetShadows(this.view.sun);
  }

  /** Another race on this road. */
  setRace(race: Race) {
    this.world!.setLights(race.car.track, race.lights);
    this.cameras.snap();
  }

  look(from: ViewName) {
    this.cameras.view = from;
    this.lookAround.reset();
    this.cameras.snap();
    this.cars.showDriver(from !== "driver");
  }

  snapCamera() {
    this.cameras.snap();
  }

  showDriver() {
    this.cars.showDriver(true);
  }

  /** Draw with nothing left out, wherever the camera looks. */
  showEverything(draw: () => void) {
    const culled: THREE.Object3D[] = [];
    this.view.scene.traverse((o) => {
      if (!o.frustumCulled) return;
      o.frustumCulled = false;
      culled.push(o);
    });
    draw();
    for (const o of culled) o.frustumCulled = true;
  }

  /** `t`: how far between the last two steps of physics. `rpm`: of the engine. */
  draw(race: Race, t: number, dt: number, rpm: number) {
    const { car, input } = race;
    const pose = race.pose(t);
    this.cars.movePlayer(car, pose, input, rpm, dt);
    this.cars.moveGhost(this.ghost ? race.ghostPose() : null);
    const others = this.traffic.update(race.traffic.vehicles, pose);
    const vehicles = others.map((v) => ({ ...v, ...SIZES[v.kind] }));
    this.shadows.update([{ ...pose, pitch: car.pitch, ...SIZES.saloon }, ...vehicles]);
    this.cars.headlights.update(vehicles);
    this.cameras.shock(car.hit);
    this.cameras.follow(car, pose, this.cars, dt);
    this.world!.update(this.view.camera); // first: the shadows are those of what is shown
    const [x, z] = [pose.x + Math.sin(pose.yaw) * 35, pose.z + Math.cos(pose.yaw) * 35];
    aimSun(this.view.sun, x, pose.y, z);
    const from = this.cameras.view;
    const aboard = from === "driver" || from === "bonnet";
    if (aboard || (BUDGET.cabinFromOutside && from !== "roadside"))
      this.cars.drawMirrors(this.view.renderer, this.view.scene, pose);
    this.view.overlay.show(aboard);
    this.view.render();
  }
}
