// Everything that is heard: the engine, the road and the shocks, mixed.
import type { Race } from "../game/race";
import { PHONE } from "../ui/layout";
import { EngineLoops } from "./engineLoops";
import { Gearbox, LIMIT } from "./gearbox";
import { Noises, type Passing } from "./noises";

const OUTSIDE = 14_000; // Hz: what goes through nothing
const INSIDE = 1_500; // and through the glass and the doors

export class Sound {
  private readonly gearbox = new Gearbox();
  private readonly data: ArrayBuffer;
  private volume = 0.5;
  private inside = false;
  private parts: {
    ctx: AudioContext;
    engine: EngineLoops;
    noises: Noises;
    cabin: BiquadFilterNode;
    master: GainNode;
  } | null = null;

  /** `data`: the loops of the engine, see services/engine.py. */
  constructor(data: ArrayBuffer) {
    this.data = data;
  }

  /** Browsers only allow sound after a key or a click. */
  start() {
    if (this.parts) return;
    // a phone that is hot would be late, and crackle: it gets more time
    const ctx = new AudioContext({ latencyHint: PHONE ? "balanced" : "interactive" });
    const engine = new EngineLoops(ctx, this.data);
    const noises = new Noises(ctx);
    const cabin = new BiquadFilterNode(ctx, { type: "lowpass", frequency: OUTSIDE, Q: 0.4 });
    const master = new GainNode(ctx, { gain: 0 });
    // a crash is ten times louder than the road: hold it, do not distort
    const limiter = new DynamicsCompressorNode(ctx, {
      threshold: -8,
      ratio: 6,
      attack: 0.002,
      release: 0.18,
    });
    const trim = new GainNode(ctx, { gain: 0.6 });
    const soft = new WaveShaperNode(ctx, { curve: rounded() }); // the last word: never above 1
    engine.output.connect(cabin);
    noises.output.connect(cabin);
    cabin.connect(master).connect(limiter).connect(trim).connect(soft).connect(ctx.destination);
    this.parts = { ctx, engine, noises, cabin, master };
  }

  /** Of the engine, also for the dashboard. */
  get rpm() {
    return this.gearbox.rpm;
  }

  /** For the gauge: `revs` from 0 to 1. */
  get engine() {
    return { revs: this.gearbox.rpm / LIMIT, gear: this.gearbox.gear + 1 };
  }

  /** Once per frame. Silent when nobody drives. */
  update(race: Race, dt: number) {
    const { car, input, running } = race;
    const changed = this.gearbox.update(Math.abs(car.forward), input.throttle, dt);
    if (!this.parts) return;
    const { ctx, engine, noises, cabin, master } = this.parts;
    const set = (param: AudioParam, value: number) =>
      param.setTargetAtTime(value, ctx.currentTime, 0.05);
    engine.update(this.gearbox.rpm, this.gearbox.load);
    noises.update(car, input.handbrake, nearest(race));
    if (changed && running) noises.shift();
    set(cabin.frequency, this.inside ? INSIDE : OUTSIDE);
    set(engine.output.gain, 1.1 + 0.9 * this.gearbox.load);
    set(master.gain, running ? this.volume * 1.6 : 0);
  }

  /** From the seat of the driver, everything is muffled. */
  setInside(inside: boolean) {
    this.inside = inside;
  }

  /** 0 to 1. */
  setVolume(volume: number) {
    this.volume = volume;
  }

  /** Everything stops, for a photo. */
  pause() {
    this.parts?.master.gain.setTargetAtTime(0, this.parts.ctx.currentTime, 0.05);
  }

  /** A shock at `speed` m/s. */
  crash(speed: number) {
    if (speed > 1) this.parts?.noises.crash(speed);
  }
}

/** Straight in the middle, bent near the limits. */
const rounded = () =>
  Float32Array.from({ length: 1025 }, (_, i) => {
    const x = i / 512 - 1;
    const over = Math.max(0, Math.abs(x) - 0.7);
    return Math.sign(x) * (Math.min(Math.abs(x), 0.7) + 0.28 * Math.tanh(over / 0.28));
  });

function nearest({ car, traffic }: Race): Passing | null {
  let found: Passing | null = null;
  for (const v of traffic.vehicles) {
    const [dx, dz] = [v.x - car.x, v.z - car.z];
    const distance = Math.hypot(dx, dz);
    if (distance > 60 || (found && found.distance < distance)) continue;
    const [ux, uz] = [dx / (distance || 1), dz / (distance || 1)];
    const closing =
      (car.vx - Math.sin(v.yaw) * v.speed) * ux + (car.vz - Math.cos(v.yaw) * v.speed) * uz;
    found = { distance, side: ux * Math.cos(car.yaw) - uz * Math.sin(car.yaw), closing };
  }
  return found;
}
