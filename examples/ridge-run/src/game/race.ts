// The rules: countdown, laps, record. No rendering and no page here.
import { autopilot } from "../sim/autopilot";
import { Car, DT, type Input } from "../sim/car";
import { blend, type Pose } from "../sim/pose";
import type { Track } from "../sim/track";
import { record, replay } from "./ghost";

export type Best = { time_ms: number; ghost: number[] };

export type RaceEvents = {
  countdown(seconds: number): void; // 3, 2, 1, then 0: go
  lap(time_ms: number, isRecord: boolean): void;
};

const START = -4; // points before the line

export class Race {
  readonly car: Car;
  readonly input: Input = { throttle: 0, brake: 0, steer: 0, handbrake: false };
  best: Best | null;
  running = false; // false: the autopilot drives behind the menu
  lapTime = 0;
  private wait = 0;
  private ghost: number[] = [];
  private previous: Pose;
  private readonly events: RaceEvents;

  constructor(track: Track, best: Best | null, events: RaceEvents) {
    this.car = new Car(track);
    this.best = best;
    this.events = events;
    this.previous = pose(this.car);
  }

  start() {
    this.car.reset(START);
    this.previous = pose(this.car);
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
    if (bot) autopilot(this.car, this.input);
    this.car.step(this.input);
    if (this.running) this.time();
  }

  /** The car between the last two steps, `t` in [0, 1]. */
  pose(t: number): Pose {
    return blend(this.previous, pose(this.car), t);
  }

  ghostPose(): Pose | null {
    return this.running && this.best ? replay(this.best.ghost, this.lapTime) : null;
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
