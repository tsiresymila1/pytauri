// A real engine: loops cut from a recording by tools/sound, all playing and turning together.
// The two nearest to the speed of the engine are heard, stretched to it: in step, they add up
// without beating. Off the throttle, the exhaust closes: lower and duller.
type Loop = { rpm: number; source: AudioBufferSourceNode; gain: GainNode };

const GLIDE = 0.03; // seconds
const START = 900; // rpm, before the first update
const CLOSED = { level: 0.42, hertz: 420 };
const OPEN = { level: 1, hertz: 5200 };

export class EngineLoops {
  readonly output: GainNode;
  private readonly ctx: AudioContext;
  private readonly exhaust: BiquadFilterNode;
  private readonly loops: Loop[] = [];

  /** `data`: the layout written by tools/sound/engine.py. */
  constructor(ctx: AudioContext, data: ArrayBuffer) {
    this.ctx = ctx;
    this.output = new GainNode(ctx);
    this.exhaust = new BiquadFilterNode(ctx, { type: "lowpass", Q: 0.3 });
    this.exhaust.connect(this.output);
    const view = new DataView(data);
    const [rate, count] = [view.getUint32(0, true), view.getUint32(4, true)];
    let at = 8;
    for (let i = 0; i < count; i++) {
      const [rpm, samples] = [view.getUint32(at, true), view.getUint32(at + 4, true)];
      this.loops.push(this.play(rpm, new Int16Array(data, at + 8, samples), rate));
      at += 8 + samples * 2;
    }
  }

  /** `load`: 0 to 1, how hard the engine pulls. */
  update(rpm: number, load: number) {
    const now = this.ctx.currentTime;
    const set = (param: AudioParam, value: number) => param.setTargetAtTime(value, now, GLIDE);
    set(this.exhaust.frequency, CLOSED.hertz * (OPEN.hertz / CLOSED.hertz) ** load);
    const level = CLOSED.level + (OPEN.level - CLOSED.level) * load;
    this.loops.forEach((loop, i) => {
      set(loop.gain.gain, level * this.share(rpm, i));
      set(loop.source.playbackRate, rpm / loop.rpm);
    });
  }

  /** How much of loop `i` is heard, between its two neighbours. */
  private share(rpm: number, i: number) {
    const { loops } = this;
    const here = loops[i].rpm;
    const next = loops[rpm <= here ? i - 1 : i + 1]?.rpm;
    if (next === undefined) return 1;
    const far = Math.min(1, (rpm - here) / (next - here));
    // half way between what two sounds alike need, and two that have nothing in common
    return (1 - far + Math.cos((far * Math.PI) / 2)) / 2;
  }

  private play(rpm: number, samples: Int16Array, rate: number): Loop {
    const buffer = this.ctx.createBuffer(1, samples.length, rate);
    buffer.copyToChannel(
      Float32Array.from(samples, (v) => v / 32768),
      0,
    );
    const source = new AudioBufferSourceNode(this.ctx, {
      buffer,
      loop: true,
      playbackRate: START / rpm,
    });
    const gain = new GainNode(this.ctx, { gain: 0 });
    source.connect(gain).connect(this.exhaust);
    source.start();
    return { rpm, source, gain };
  }
}
