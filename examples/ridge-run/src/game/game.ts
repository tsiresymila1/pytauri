// Ties the parts together: the race, the picture, the sound, the page.
import { Sound } from "../audio/sound";
import type { Assets } from "../scene/assets";
import { setMoment } from "../scene/daylight";
import { FrameRate } from "../scene/frameRate";
import { Stage } from "../scene/stage";
import type { View } from "../scene/view";
import { DT } from "../sim/car";
import { inTown, type Track } from "../sim/track";
import { TOWN_LIMIT } from "../sim/traffic";
import { clock } from "../ui/dom";
import { leaveFullscreen, toggleFullscreen, toggleMaximized } from "../ui/fullscreen";
import { hud } from "../ui/hud";
import { loading } from "../ui/loading";
import { Menu } from "../ui/menu";
import { Pause } from "../ui/pause";
import { vibrate } from "../ui/vibrate";
import { Controls } from "./controls";
import { PhotoMode } from "./photoMode";
import { Preferences } from "./preferences";
import { Race } from "./race";
import { rehearse } from "./rehearse";
import { fetchBest, fetchTrack, saveBest } from "./records";
import { VEHICLES } from "./settings";

export class Game {
  race!: Race; // set by the first `load`
  /** Settles when Python has the last record. */
  saved: Promise<void> = Promise.resolve();
  readonly preferences: Preferences;
  private readonly view: View;
  readonly stage: Stage;
  private readonly frameRate: FrameRate;
  private readonly photo: PhotoMode;
  private readonly sound: Sound;
  private readonly controls = new Controls(
    () => this.race.running,
    (code) => this.onKey(code),
  );
  private readonly menu = new Menu(
    (seed) => this.drive(seed),
    (seed) => this.load(seed),
  );
  private readonly pause = new Pause(
    () => this.sound.pause(),
    () => this.start(),
    () => this.showMenu(),
  );
  private track!: Track;
  private seed = -1;
  private last = performance.now();
  private debt = 0; // seconds the physics is behind the screen

  constructor(view: View, assets: Assets, engine: ArrayBuffer) {
    this.view = view;
    this.sound = new Sound(engine);
    this.stage = new Stage(view, assets);
    this.frameRate = new FrameRate(view, hud.performance);
    this.photo = new PhotoMode(view);
    view.renderer.domElement.ondblclick = () => void toggleMaximized();
    // a call, another app: the race waits
    document.addEventListener("visibilitychange", () => {
      if (document.hidden && this.race?.running && !this.photo.active) this.pause.set(true);
    });
    const { stage, sound, frameRate } = this;
    this.preferences = new Preferences(
      { view, stage, sound, frameRate, steering: this.controls.steering },
      { onLight: () => void this.changeLight(), onRules: () => void this.changeRules() },
    );
    this.preferences.applyAll();
  }

  /** Fetch a road and show it behind the menu. Tells whether it worked. */
  async load(seed: number): Promise<boolean> {
    try {
      loading.show("Drawing the road", 0.6);
      const track = await fetchTrack(seed);
      loading.show("Building the mountain", 0.7);
      await loading.painted();
      this.track = track;
      this.seed = seed;
      this.stage.setRoad(track);
      await this.prepare();
      await this.rehearse();
      this.showMenu();
      loading.hide();
      return true;
    } catch (e) {
      const reason = `The road could not be loaded: ${e}`;
      if (this.seed < 0) loading.fail(reason);
      else {
        loading.hide(); // the road before still works
        this.menu.describe(reason);
      }
      return false;
    }
  }

  start() {
    this.race.start();
    this.photo.leave();
    this.pause.set(false);
    this.stage.snapCamera();
    this.menu.show(false);
    hud.show(true);
  }

  /** One frame of the screen: as many steps of physics as the time that passed. */
  tick(now: number) {
    const dt = Math.min(0.1, Math.max(0, (now - this.last) / 1000));
    this.last = now;
    this.frameRate.tick(now);
    if (this.photo.active) return this.photo.draw();
    if (this.pause.active) return this.view.render();
    if (this.race.running) {
      this.controls.read(this.race.input);
      this.stage.lookAround.hold(this.controls.look());
    }
    for (this.debt += dt; this.debt >= DT; this.debt -= DT) this.race.step();
    this.draw(this.debt / DT, dt);
  }

  /** `t`: how far between the last two steps of physics. */
  draw(t: number, dt: number) {
    const { car, running, lapTime } = this.race;
    this.stage.draw(this.race, t, dt, this.sound.rpm);
    const limit = inTown(this.track, car.index) ? TOWN_LIMIT : null;
    if (running) {
      this.sound.crash(car.hit);
      if (car.hit > 2) vibrate(Math.min(160, car.hit * 12));
      hud.beam(this.stage.cars.headlights.beam);
      hud.update(Math.abs(car.forward), lapTime, limit, this.sound.engine);
    }
    car.hit = 0;
    this.sound.update(this.race, dt);
  }

  private rehearse = () => rehearse(this.race, this.stage, this.view, () => this.draw(1, 0));

  private async changeLight() {
    setMoment(this.preferences.values.moment, this.view.scene, this.view.sun);
    this.stage.cars.headlights.automatic();
    // the first time, `load` does the rest; in the pause, the race must stay where it is
    if (!this.track || this.race.running) return;
    loading.show("Changing the light", 0.5);
    await this.rehearse();
    loading.hide();
  }

  private async changeRules() {
    if (!this.track) return;
    await this.prepare();
    this.showBest();
  }

  /** A new race on the same road: the record depends on its rules. */
  async prepare() {
    const { traffic, difficulty } = this.preferences.values;
    const rules = { vehicles: VEHICLES[traffic], difficulty };
    const best = await fetchBest(this.seed, rules);
    this.race = new Race(this.track, best, rules, {
      countdown: (seconds) => hud.say(seconds ? String(seconds) : "Go", seconds ? 0 : 1600),
      lap: (time_ms, isRecord) => this.onLap(time_ms, isRecord),
      redLight: (penalty) => hud.say(`Red light: +${penalty} s`, 2500),
    });
    this.stage.setRace(this.race);
  }

  private async drive(seed: number) {
    this.sound.start(); // during the click: browsers refuse the sound later
    if (seed === this.seed || (await this.load(seed))) this.start();
  }

  private showMenu() {
    this.race.stop();
    this.photo.leave();
    this.pause.set(false);
    this.menu.show(true);
    hud.show(false);
    hud.say("");
    this.showBest();
  }

  private onKey(code: string) {
    if (this.photo.active) {
      if (code === "KeyP" || code === "Escape") this.leavePhotos();
      if (code === "Enter") void this.photo.save();
      return;
    }
    if (code === "KeyR") this.start();
    if (code === "KeyC") this.preferences.nextView();
    if (code === "KeyL") hud.sayBeam(this.stage.cars.headlights.next());
    if (code === "KeyM") this.preferences.mute();
    if (code === "KeyP" && !this.pause.active) this.takePhotos();
    if (code === "KeyF" || code === "F11") void toggleFullscreen();
    if (code === "Escape")
      void leaveFullscreen().then((left) => left || this.pause.set(!this.pause.active));
  }

  private takePhotos() {
    this.stage.showDriver();
    this.stage.lookAround.enabled = false;
    this.sound.pause();
    this.photo.enter(this.race.pose(1));
  }

  private leavePhotos() {
    this.photo.leave();
    this.stage.lookAround.enabled = true;
    this.stage.look(this.preferences.values.view);
  }

  private onLap(time_ms: number, isRecord: boolean) {
    hud.say(isRecord ? `New best ${clock(time_ms)}` : clock(time_ms), 3000);
    this.showBest();
    const { best, rules } = this.race;
    if (!isRecord || !best) return;
    this.saved = saveBest(this.seed, rules, best).catch((e) =>
      hud.say(`Lap not saved: ${e}`, 5000),
    );
  }

  private showBest() {
    const { best } = this.race;
    const text = best ? `Best ${clock(best.time_ms)}` : "No lap yet";
    hud.best(text);
    this.menu.describe(`${(this.track.length / 1000).toFixed(1)} km. ${text}.`);
  }
}
