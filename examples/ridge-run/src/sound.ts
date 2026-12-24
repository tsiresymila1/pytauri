// Engine and tyres, synthesised: no audio file to ship.
export class Sound {
  private ctx: AudioContext | null = null;
  private engine!: OscillatorNode;
  private sub!: OscillatorNode;
  private filter!: BiquadFilterNode;
  private engineGain!: GainNode;
  private tyres!: GainNode;
  private master!: GainNode;
  muted = false;

  /** Browsers only allow sound after a key or a click. */
  start() {
    if (this.ctx) return;
    const ctx = (this.ctx = new AudioContext());
    this.master = new GainNode(ctx, { gain: this.muted ? 0 : 0.5 });
    this.master.connect(ctx.destination);
    this.filter = new BiquadFilterNode(ctx, { type: "lowpass", frequency: 500, Q: 2 });
    this.engineGain = new GainNode(ctx, { gain: 0 });
    this.engine = new OscillatorNode(ctx, { type: "sawtooth" });
    this.sub = new OscillatorNode(ctx, { type: "square" });
    this.engine.connect(this.filter);
    this.sub.connect(this.filter);
    this.filter.connect(this.engineGain).connect(this.master);
    const noise = ctx.createBuffer(1, ctx.sampleRate, ctx.sampleRate);
    const data = noise.getChannelData(0);
    for (let i = 0; i < data.length; i++) data[i] = Math.random() * 2 - 1;
    const source = new AudioBufferSourceNode(ctx, { buffer: noise, loop: true });
    const band = new BiquadFilterNode(ctx, { type: "bandpass", frequency: 1500, Q: 3 });
    this.tyres = new GainNode(ctx, { gain: 0 });
    source.connect(band).connect(this.tyres).connect(this.master);
    this.engine.start();
    this.sub.start();
    source.start();
  }

  update(rpm: number, throttle: number, slide: number, running: boolean) {
    if (!this.ctx) return;
    const t = this.ctx.currentTime;
    const f = 45 + rpm * 150;
    this.engine.frequency.setTargetAtTime(f, t, 0.03);
    this.sub.frequency.setTargetAtTime(f / 2, t, 0.03);
    this.filter.frequency.setTargetAtTime(350 + rpm * 1100 + throttle * 900, t, 0.05);
    this.engineGain.gain.setTargetAtTime(running ? 0.1 + throttle * 0.1 : 0, t, 0.05);
    this.tyres.gain.setTargetAtTime(running ? Math.min(0.35, Math.max(0, slide - 2.5) * 0.06) : 0, t, 0.05);
  }

  toggle() {
    this.muted = !this.muted;
    this.master?.gain.setValueAtTime(this.muted ? 0 : 0.5, this.ctx!.currentTime);
  }
}
