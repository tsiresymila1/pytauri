// Ties the parts together: the race, the picture, the sound, the page.
import * as api from "../client/apiClient";
import type { Assets } from "../scene/assets";
import { Cars } from "../scene/cars";
import { ChaseCamera } from "../scene/chaseCamera";
import { FrameRate } from "../scene/frameRate";
import { aimSun } from "../scene/sky";
import type { View } from "../scene/view";
import { World } from "../scene/world";
import { DT } from "../sim/car";
import { parseTrack } from "../sim/track";
import { clock } from "../ui/dom";
import { hud } from "../ui/hud";
import { Menu } from "../ui/menu";
import { Controls } from "./controls";
import { Race } from "./race";
import { Sound } from "./sound";

export class Game {
  race!: Race; // set by the first `load`
  /** Settles when Python has the last record. */
  saved: Promise<void> = Promise.resolve();
  private readonly view: View;
  private readonly assets: Assets;
  private readonly cars: Cars;
  private readonly camera: ChaseCamera;
  private readonly frameRate: FrameRate;
  private readonly sound = new Sound();
  private readonly controls = new Controls(
    () => this.race.running,
    (code) => this.onKey(code),
  );
  private readonly menu = new Menu(
    (seed) => this.drive(seed),
    (seed) => this.load(seed),
  );
  private world: World | null = null;
  private seed = -1;
  private last = performance.now();
  private debt = 0; // seconds the physics is behind the screen

  constructor(view: View, assets: Assets) {
    this.view = view;
    this.assets = assets;
    this.cars = new Cars(view.scene, assets);
    this.camera = new ChaseCamera(view.camera);
    this.frameRate = new FrameRate(view, hud.performance);
  }

  /** Fetch a road and show it behind the menu. Tells whether it worked. */
  async load(seed: number): Promise<boolean> {
    this.menu.busy(true);
    try {
      const [buffer, best] = await Promise.all([api.trackLoad({ seed }), api.recordGet({ seed })]);
      const track = parseTrack(buffer);
      this.race = new Race(track, best, {
        countdown: (seconds) => hud.say(seconds ? String(seconds) : "Go", seconds ? 0 : 1600),
        lap: (time_ms, isRecord) => this.onLap(time_ms, isRecord),
      });
      this.seed = seed;
      this.replaceWorld(new World(track, this.assets));
      await this.view.warmUp();
      this.showMenu();
      this.menu.busy(false);
      return true;
    } catch (e) {
      this.menu.describe(`The road could not be loaded: ${e}`);
      this.menu.busy(this.seed < 0); // the road before still works
      return false;
    }
  }

  start() {
    this.race.start();
    this.camera.snap();
    this.menu.show(false);
    hud.show(true);
  }

  /** One frame of the screen: as many steps of physics as the time that passed. */
  tick(now: number) {
    const dt = Math.min(0.1, Math.max(0, (now - this.last) / 1000));
    this.last = now;
    if (this.race.running) this.controls.read(this.race.input);
    for (this.debt += dt; this.debt >= DT; this.debt -= DT) this.race.step();
    this.draw(this.debt / DT, dt);
    this.frameRate.tick(now);
  }

  /** `t`: how far between the last two steps of physics. */
  draw(t: number, dt: number) {
    const { car, input, running, lapTime } = this.race;
    const pose = this.race.pose(t);
    this.cars.movePlayer(car, pose, input, dt);
    this.cars.moveGhost(this.race.ghostPose());
    this.camera.follow(car, pose, dt);
    aimSun(
      this.view.sun,
      pose.x + Math.sin(pose.yaw) * 25,
      pose.y,
      pose.z + Math.cos(pose.yaw) * 25,
    );
    this.world?.update(this.view.camera);
    if (running) hud.update(Math.abs(car.forward), lapTime);
    this.sound.update(car, input.throttle, running);
    this.view.render();
  }

  private async drive(seed: number) {
    this.sound.start(); // during the click: browsers refuse the sound later
    if (seed === this.seed || (await this.load(seed))) this.start();
  }

  private showMenu() {
    this.race.stop();
    this.menu.show(true);
    hud.show(false);
    hud.say("");
    this.showBest();
  }

  private onKey(code: string) {
    if (code === "KeyR") this.start();
    if (code === "KeyM") this.sound.toggle();
    if (code === "Escape") this.showMenu();
  }

  private onLap(time_ms: number, isRecord: boolean) {
    hud.say(isRecord ? `New best ${clock(time_ms)}` : clock(time_ms), 3000);
    this.showBest();
    if (isRecord) this.saved = this.save();
  }

  private async save() {
    const { best } = this.race;
    if (!best) return;
    try {
      await api.recordSave({ seed: this.seed, ...best });
    } catch (e) {
      hud.say(`Lap not saved: ${e}`, 5000);
    }
  }

  private showBest() {
    const { best, car } = this.race;
    const text = best ? `Best ${clock(best.time_ms)}` : "No lap yet";
    hud.best(text);
    this.menu.describe(`${(car.track.length / 1000).toFixed(1)} km. ${text}.`);
  }

  private replaceWorld(world: World) {
    if (this.world) {
      this.view.scene.remove(this.world.group);
      this.world.dispose();
    }
    this.world = world;
    this.view.scene.add(world.group);
    this.camera.snap();
  }
}
