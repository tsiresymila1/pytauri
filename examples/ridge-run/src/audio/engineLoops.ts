// The loops computed by Python, all playing together and turning together: the two nearest to
// the speed of the engine are heard, stretched to it. In step, they add up without beating.
type Loop = {
  rpm: number;
  off: AudioBufferSourceNode;
  on: AudioBufferSourceNode;
  offGain: GainNode;
  onGain: GainNode;
};

const GLIDE = 0.03; // seconds
const START = 900; // rpm, before the first update

export class EngineLoops {
  readonly output: GainNode;
  private readonly ctx: AudioContext;
  private readonly loops: Loop[] = [];

  /** `data`: the layout written by `pack()` in services/engine.py. */
  constructor(ctx: AudioContext, data: ArrayBuffer) {
    this.ctx = ctx;
    this.output = new GainNode(ctx);
    const view = new DataView(data);
    const [rate, count] = [view.getUint32(0, true), view.getUint32(4, true)];
    let at = 8;
    for (let i = 0; i < count; i++) {
      const [rpm, samples] = [view.getUint32(at, true), view.getUint32(at + 4, true)];
      const [off, offGain] = this.play(data, at + 8, samples, rate, START / rpm);
      const [on, onGain] = this.play(data, at + 8 + samples * 2, samples, rate, START / rpm);
      this.loops.push({ rpm, off, on, offGain, onGain });
      at += 8 + samples * 4;
    }
  }

  /** `load`: 0 to 1, how hard the engine pulls. */
  update(rpm: number, load: number) {
    const now = this.ctx.currentTime;
    const set = (param: AudioParam, value: number) => param.setTargetAtTime(value, now, GLIDE);
    const pull = Math.sin((load * Math.PI) / 2);
    const coast = Math.cos((load * Math.PI) / 2);
    this.loops.forEach((loop, i) => {
      const share = this.share(rpm, i);
      set(loop.offGain.gain, share * coast * 0.55);
      set(loop.onGain.gain, share * pull);
      set(loop.off.playbackRate, rpm / loop.rpm);
      set(loop.on.playbackRate, rpm / loop.rpm);
    });
  }

  /** How much of loop `i` is heard; the power of the two neighbours adds up to one. */
  private share(rpm: number, i: number) {
    const { loops } = this;
    const here = loops[i].rpm;
    if (rpm <= here) {
      const below = loops[i - 1]?.rpm;
      return below === undefined
        ? 1
        : Math.sin((Math.max(0, (rpm - below) / (here - below)) * Math.PI) / 2);
    }
    const above = loops[i + 1]?.rpm;
    return above === undefined
      ? 1
      : Math.cos((Math.min(1, (rpm - here) / (above - here)) * Math.PI) / 2);
  }

  private play(data: ArrayBuffer, at: number, samples: number, rate: number, speed: number) {
    const buffer = this.ctx.createBuffer(1, samples, rate);
    buffer.copyToChannel(
      Float32Array.from(new Int16Array(data, at, samples), (v) => v / 32768),
      0,
    );
    const source = new AudioBufferSourceNode(this.ctx, { buffer, loop: true, playbackRate: speed });
    const gain = new GainNode(this.ctx, { gain: 0 });
    source.connect(gain).connect(this.output);
    source.start();
    return [source, gain] as const;
  }
}
