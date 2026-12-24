// Everything that is seen, moved to where the simulation says.
import type { Race } from "../game/race";
import type { Track } from "../sim/track";
import type { Assets } from "./assets";
import { Cameras, type ViewName } from "./cameras";
import { Cars } from "./cars";
import { aimSun } from "./sky";
import { TrafficCars } from "./traffic/trafficCars";
import type { View } from "./view";
import { World } from "./world";

export class Stage {
  private readonly view: View;
  private readonly assets: Assets;
  private readonly cars: Cars;
  private readonly traffic: TrafficCars;
  private readonly cameras: Cameras;
  private world: World | null = null;

  constructor(view: View, assets: Assets) {
    this.view = view;
    this.assets = assets;
    this.cars = new Cars(view.scene, assets);
    this.traffic = new TrafficCars(assets.traffic);
    this.cameras = new Cameras(view.camera);
    view.scene.add(this.traffic.group);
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
  }

  /** Another race on this road. */
  setRace(race: Race) {
    this.world!.setLights(race.car.track, race.lights);
    this.cameras.snap();
  }

  look(from: ViewName) {
    this.cameras.view = from;
    this.cameras.snap();
    this.cars.showDriver(from !== "driver");
  }

  snapCamera() {
    this.cameras.snap();
  }

  showDriver() {
    this.cars.showDriver(true);
  }

  /** `t`: how far between the last two steps of physics. */
  draw(race: Race, t: number, dt: number) {
    const { car, input } = race;
    const pose = race.pose(t);
    this.cars.movePlayer(car, pose, input, dt);
    this.cars.moveGhost(race.ghostPose());
    this.traffic.update(race.traffic.vehicles, pose);
    this.cameras.shock(car.hit);
    this.cameras.follow(car, pose, dt);
    const [x, z] = [pose.x + Math.sin(pose.yaw) * 25, pose.z + Math.cos(pose.yaw) * 25];
    aimSun(this.view.sun, x, pose.y, z);
    this.world!.update(this.view.camera);
    this.view.render();
  }
}
