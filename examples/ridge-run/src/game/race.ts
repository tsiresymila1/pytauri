// The rules: countdown, laps, record, red lights. No rendering and no page here.
import { Assist, type Difficulty } from "../sim/assist";
import { autopilot } from "../sim/autopilot";
import { Car, DT, type Input } from "../sim/car";
import { collide } from "../sim/collisions";
import { Lights } from "../sim/lights";
import { blend, type Pose } from "../sim/pose";
import type { Track } from "../sim/track";
import { LANE, Traffic } from "../sim/traffic";
import { record, replay } from "./ghost";

export type Best = { time_ms: number; ghost: number[] };

/** `vehicles`: how many others are on the road; 0 is a time trial. */
export type RaceRules = { vehicles: number; difficulty: Difficulty };

export type RaceEvents = {
  countdown(seconds: number): void; // 3, 2, 1, then 0: go
  lap(time_ms: number, isRecord: boolean): void;
  redLight(penalty: number): void; // seconds added to the lap
};

const START = -4; // points before the line
const RED_LIGHT = 5; // seconds

export class Race {
  readonly car: Car;
  readonly lights: Lights;
  readonly traffic: Traffic;
  readonly rules: RaceRules;
  readonly input: Input = { throttle: 0, brake: 0, steer: 0, handbrake: false };
  best: Best | null;
  running = false; // false: the autopilot drives behind the menu
  lapTime = 0;
  private readonly assist: Assist;
  private wait = 0;
  private ghost: number[] = [];
  private previous: Pose;
  private readonly events: RaceEvents;

  constructor(track: Track, best: Best | null, rules: RaceRules, events: RaceEvents) {
    const { vehicles } = rules;
    this.rules = rules;
    this.assist = new Assist(rules.difficulty);
    this.car = new Car(track);
    this.lights = new Lights(track);
    this.lights.working = vehicles > 0;
    this.traffic = new Traffic(track, this.lights, vehicles);
    this.best = best;
    this.events = events;
    this.previous = pose(this.car);
  }

  /** Everybody back to where the race starts. */
  reset() {
    this.car.reset(START);
    this.lights.reset();
    this.traffic.reset();
    this.previous = pose(this.car);
  }

  start() {
    this.reset();
    this.running = true;
    this.lapTime = 0;
    this.ghost = [];
    this.wait = 3;
    this.events.countdown(3);
  }

  stop() {
    this.running = false;
  }

  /** One step of DT seconds. */
  step(bot = !this.running) {
    this.previous = pose(this.car);
    if (this.running && this.wait > 0) return this.countDown();
    const before = this.car.progress;
    if (bot) this.drive();
    this.lights.step(DT);
    this.traffic.step(DT, this.car);
    this.car.step(bot ? this.input : this.assist.correct(this.car, this.input));
    collide(this.car, this.traffic.vehicles);
    if (!this.running) return;
    if (this.lights.passedRed(before, this.car.progress)) {
      this.lapTime += RED_LIGHT;
      this.events.redLight(RED_LIGHT);
    }
    this.time();
  }

  /** The car between the last two steps, `t` in [0, 1]. */
  pose(t: number): Pose {
    return blend(this.previous, pose(this.car), t);
  }

  ghostPose(): Pose | null {
    return this.running && this.best ? replay(this.best.ghost, this.lapTime) : null;
  }

  private drive() {
    const alone = this.traffic.vehicles.length === 0;
    autopilot(this.car, this.input, {
      offset: alone ? 0 : -LANE,
      limit: alone ? Infinity : this.traffic.safeSpeed(this.car),
    });
  }

  private countDown() {
    const before = Math.ceil(this.wait);
    this.wait -= DT;
    const now = Math.max(0, Math.ceil(this.wait));
    if (now !== before) this.events.countdown(now);
  }

  private time() {
    // the clock runs from the line, not from the grid a few metres before it
    if (this.car.progress < 0) return;
    record(this.ghost, this.lapTime, this.car);
    this.lapTime += DT;
    if (this.car.progress < this.car.track.length) return;
    this.car.progress -= this.car.track.length;
    this.finishLap();
  }

  private finishLap() {
    const time_ms = Math.round(this.lapTime * 1000);
    const isRecord = !this.best || time_ms < this.best.time_ms;
    if (isRecord) this.best = { time_ms, ghost: this.ghost };
    this.ghost = [];
    this.lapTime = 0;
    this.events.lap(time_ms, isRecord);
  }
}

const pose = ({ x, y, z, yaw }: Car): Pose => ({ x, y, z, yaw });
