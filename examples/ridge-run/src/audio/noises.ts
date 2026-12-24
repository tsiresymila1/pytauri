// What is not the engine: tyres on the road, wind, squeals, gravel, and the others' cars.
import type { Car } from "../sim/car";
import { ROAD } from "../sim/track";

type Voice = { gain: GainNode; filter: BiquadFilterNode };

/** Relative places of the car and the nearest vehicle. */
export type Passing = { distance: number; side: number; closing: number }; // m, -1 right to 1 left, m/s

export class Noises {
  readonly output: GainNode;
  private readonly ctx: AudioContext;
  private readonly noise: AudioBuffer;
  private readonly road: Voice;
  private readonly wind: Voice;
  private readonly gravel: Voice;
  private readonly squeal: Voice[];
  private readonly passing: Voice;
  private readonly pan: StereoPannerNode;

  constructor(ctx: AudioContext) {
    this.ctx = ctx;
    this.output = new GainNode(ctx);
    this.noise = pinkNoise(ctx);
    this.road = this.voice("lowpass", 220, 0.6);
    this.wind = this.voice("bandpass", 700, 0.5);
    this.gravel = this.voice("bandpass", 1900, 0.7);
    // rubber sings on a few notes close together, not on a pure one
    this.squeal = [760, 1130, 1480].map((hz) => this.voice("bandpass", hz, 22));
    this.pan = new StereoPannerNode(ctx);
    this.pan.connect(this.output);
    this.passing = this.voice("lowpass", 900, 0.5, this.pan);
  }

  update(car: Car, handbrake: boolean, nearest: Passing | null) {
    const speed = Math.hypot(car.forward, car.lateral);
    const fast = speed / 60;
    this.set(this.road, 0.9 * fast ** 1.2, 130 + 420 * fast);
    this.set(this.wind, 0.55 * fast ** 2.4, 420 + 900 * fast);
    const off = Math.abs(car.offset) > ROAD ? Math.min(1, speed / 14) : 0;
    this.set(this.gravel, off * 0.8, 1500 + 700 * fast);

    const slide = Math.abs(car.lateral) - 3.2 + (handbrake && speed > 6 ? 1.5 : 0);
    const cry = off ? 0 : Math.min(1, Math.max(0, slide) / 6) * Math.min(1, speed / 9);
    const strain = 1 + 0.14 * fast + 0.03 * Math.sin(this.ctx.currentTime * 31); // it trembles
    [760, 1130, 1480].forEach((hz, i) =>
      this.set(this.squeal[i], cry * (3.2 - i * 0.7), hz * strain),
    );

    const near = nearest ? Math.min(1, (5 / Math.max(5, nearest.distance)) ** 1.6) : 0;
    const doppler = nearest ? 1 + Math.max(-0.35, Math.min(0.35, nearest.closing / 90)) : 1;
    this.set(this.passing, near * (0.35 + fast * 0.6), 800 * doppler);
    this.pan.pan.setTargetAtTime(nearest ? -nearest.side * 0.8 : 0, this.ctx.currentTime, 0.05);
  }

  /** A shock at `speed` m/s: a dull blow, then sheet metal. */
  crash(speed: number) {
    const strength = Math.min(1, speed / 14);
    this.burst("lowpass", 130 + 60 * strength, 0.8, 5 * strength, 0.16 + 0.12 * strength);
    this.burst("bandpass", 900 + Math.random() * 500, 1.4, 1.6 * strength, 0.12);
    if (strength > 0.35)
      this.burst("bandpass", 2600 + Math.random() * 900, 3, 1.4 * strength, 0.35);
  }

  /** The knock of a gear. */
  shift() {
    this.burst("lowpass", 260, 1, 0.5, 0.05);
  }

  private burst(
    type: BiquadFilterType,
    frequency: number,
    Q: number,
    level: number,
    seconds: number,
  ) {
    const now = this.ctx.currentTime;
    const source = new AudioBufferSourceNode(this.ctx, { buffer: this.noise });
    const filter = new BiquadFilterNode(this.ctx, { type, frequency, Q });
    const gain = new GainNode(this.ctx, { gain: 0 });
    gain.gain.setValueAtTime(level, now);
    gain.gain.exponentialRampToValueAtTime(0.001, now + seconds * 3);
    source.connect(filter).connect(gain).connect(this.output);
    source.start(now, Math.random() * 2, seconds * 3);
  }

  private set({ gain, filter }: Voice, level: number, frequency: number) {
    gain.gain.setTargetAtTime(level, this.ctx.currentTime, 0.06);
    filter.frequency.setTargetAtTime(frequency, this.ctx.currentTime, 0.06);
  }

  private voice(
    type: BiquadFilterType,
    frequency: number,
    Q: number,
    to: AudioNode = this.output,
  ): Voice {
    const source = new AudioBufferSourceNode(this.ctx, { buffer: this.noise, loop: true });
    const filter = new BiquadFilterNode(this.ctx, { type, frequency, Q });
    const gain = new GainNode(this.ctx, { gain: 0 });
    source.connect(filter).connect(gain).connect(to);
    source.start(0, Math.random() * 2); // not all from the same place: they would add up
    return { gain, filter };
  }
}

/** Softer than white noise: as much in each octave, like wind or a road. */
function pinkNoise(ctx: AudioContext) {
  const buffer = ctx.createBuffer(1, ctx.sampleRate * 4, ctx.sampleRate);
  const data = buffer.getChannelData(0);
  let [a, b, c] = [0, 0, 0];
  for (let i = 0; i < data.length; i++) {
    const white = Math.random() * 2 - 1;
    a = 0.99765 * a + white * 0.099;
    b = 0.963 * b + white * 0.2965;
    c = 0.57 * c + white * 1.0527;
    data[i] = (a + b + c + white * 0.1848) * 0.12;
  }
  return buffer;
}
