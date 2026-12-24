// Ties the parts together: the race, the picture, the sound, the page.
import { Sound } from "../audio/sound";
import type { Assets } from "../scene/assets";
import { VIEWS } from "../scene/cameras";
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
import { Options } from "../ui/options";
import { Controls } from "./controls";
import { PhotoMode } from "./photoMode";
import { Race } from "./race";
import { rehearse } from "./rehearse";
import { fetchBest, fetchTrack, saveBest } from "./records";
import { loadSettings, saveSettings, type Settings, VEHICLES } from "./settings";

export class Game {
  race!: Race; // set by the first `load`
  /** Settles when Python has the last record. */
  saved: Promise<void> = Promise.resolve();
  readonly settings = loadSettings();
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
  private readonly options = new Options(this.settings, (name) => this.apply(name));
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
    for (const name of ["view", "moment", "units", "quality", "volume"] as const) this.apply(name);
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
      hud.update(Math.abs(car.forward), lapTime, limit);
    }
    car.hit = 0;
    this.sound.update(this.race, dt);
  }

  /** A setting changed. */
  private apply(name: keyof Settings) {
    const { settings } = this;
    saveSettings(settings);
    if (name === "view") {
      this.stage.look(settings.view);
      this.sound.setInside(settings.view === "driver");
    }
    if (name === "moment") void this.changeLight();
    if (name === "units") hud.units = settings.units;
    if (name === "quality") this.frameRate.setQuality(settings.quality);
    if (name === "volume") this.sound.setVolume(Number(settings.volume) / 100);
    if (name === "traffic" && this.track) void this.prepare().then(() => this.showBest());
  }

  private rehearse = () => rehearse(this.race, this.stage, this.view, () => this.draw(1, 0));

  private async changeLight() {
    setMoment(this.settings.moment, this.view.scene, this.view.sun);
    if (!this.track) return; // the first time, `load` does the rest
    loading.show("Changing the light", 0.5);
    await this.rehearse();
    loading.hide();
  }

  /** A new race on the same road: the record depends on the traffic. */
  async prepare() {
    const vehicles = VEHICLES[this.settings.traffic];
    const best = await fetchBest(this.seed, vehicles > 0);
    this.race = new Race(this.track, best, vehicles, {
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
    if (code === "KeyC") this.nextView();
    if (code === "KeyM") this.mute();
    if (code === "KeyP") this.takePhotos();
    if (code === "KeyF" || code === "F11") void toggleFullscreen();
    if (code === "Escape") void leaveFullscreen().then((left) => left || this.showMenu());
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
    this.stage.look(this.settings.view);
  }

  private nextView() {
    this.settings.view = VIEWS[(VIEWS.indexOf(this.settings.view) + 1) % VIEWS.length];
    this.options.show(this.settings);
    this.apply("view");
  }

  private mute() {
    this.settings.volume = this.settings.volume === "0" ? "50" : "0";
    this.options.show(this.settings);
    this.apply("volume");
  }

  private onLap(time_ms: number, isRecord: boolean) {
    hud.say(isRecord ? `New best ${clock(time_ms)}` : clock(time_ms), 3000);
    this.showBest();
    const { best, traffic } = this.race;
    if (!isRecord || !best) return;
    this.saved = saveBest(this.seed, traffic.vehicles.length > 0, best).catch((e) =>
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
