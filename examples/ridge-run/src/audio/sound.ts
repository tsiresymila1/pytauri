// Engine and tyres, synthesised: no audio file to ship.
import type { Car } from "../sim/car";

export class Sound {
  private ctx: AudioContext | null = null;
  private engine!: OscillatorNode;
  private sub!: OscillatorNode;
  private filter!: BiquadFilterNode;
  private engineGain!: GainNode;
  private tyres!: GainNode;
  private master!: GainNode;
  private volume = 0.5;

  /** Browsers only allow sound after a key or a click. */
  start() {
    if (this.ctx) return;
    const ctx = (this.ctx = new AudioContext());
    this.master = new GainNode(ctx, { gain: this.volume });
    this.master.connect(ctx.destination);
    this.startEngine(ctx);
    this.startTyres(ctx);
  }

  private startEngine(ctx: AudioContext) {
    this.engine = new OscillatorNode(ctx, { type: "sawtooth" });
    this.sub = new OscillatorNode(ctx, { type: "square" });
    this.filter = new BiquadFilterNode(ctx, { type: "lowpass", frequency: 500, Q: 2 });
    this.engineGain = new GainNode(ctx, { gain: 0 });
    this.engine.connect(this.filter);
    this.sub.connect(this.filter);
    this.filter.connect(this.engineGain).connect(this.master);
    this.engine.start();
    this.sub.start();
  }

  /** White noise through a band-pass filter. */
  private startTyres(ctx: AudioContext) {
    const buffer = ctx.createBuffer(1, ctx.sampleRate, ctx.sampleRate);
    buffer.copyToChannel(
      Float32Array.from({ length: ctx.sampleRate }, () => Math.random() * 2 - 1),
      0,
    );
    const noise = new AudioBufferSourceNode(ctx, { buffer, loop: true });
    const band = new BiquadFilterNode(ctx, { type: "bandpass", frequency: 1500, Q: 3 });
    this.tyres = new GainNode(ctx, { gain: 0 });
    noise.connect(band).connect(this.tyres).connect(this.master);
    noise.start();
  }

  update(car: Car, throttle: number, running: boolean) {
    if (!this.ctx) return;
    const now = this.ctx.currentTime;
    const set = (param: AudioParam, value: number) => param.setTargetAtTime(value, now, 0.04);
    const rpm = engineSpeed(Math.abs(car.forward));
    const slide = Math.abs(car.lateral);
    set(this.engine.frequency, 45 + rpm * 150);
    set(this.sub.frequency, (45 + rpm * 150) / 2);
    set(this.filter.frequency, 350 + rpm * 1100 + throttle * 900);
    set(this.engineGain.gain, running ? 0.1 + throttle * 0.1 : 0);
    set(this.tyres.gain, running ? Math.min(0.35, Math.max(0, slide - 2.5) * 0.06) : 0);
  }

  /** 0 to 1. */
  setVolume(volume: number) {
    this.volume = volume;
    if (this.ctx) this.master.gain.setTargetAtTime(volume, this.ctx.currentTime, 0.02);
  }

  /** A shock at `speed` m/s: a short, dull noise. */
  crash(speed: number) {
    if (!this.ctx || speed < 1) return;
    const { currentTime: now } = this.ctx;
    const thud = new OscillatorNode(this.ctx, { type: "triangle", frequency: 110 });
    thud.frequency.exponentialRampToValueAtTime(35, now + 0.25);
    const fade = new GainNode(this.ctx, { gain: Math.min(0.9, speed * 0.09) });
    fade.gain.exponentialRampToValueAtTime(0.001, now + 0.3);
    thud.connect(fade).connect(this.master);
    thud.start();
    thud.stop(now + 0.32);
  }
}

/** 0 to 1. Five gears: the pitch climbs, then drops at each change. */
function engineSpeed(speed: number) {
  const gear = Math.min(4, Math.floor(speed / 13));
  return Math.min(1, (speed - gear * 13) / 16 + gear * 0.06);
}
