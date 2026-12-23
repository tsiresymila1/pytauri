<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref } from "vue";
import { withBase } from "vitepress";

const CREATE = "uvx pytauri-next-cli new my-app";

// ---------------------------------------------------------------- copy
const copied = ref("");
async function copy(text: string) {
  await navigator.clipboard.writeText(text);
  copied.value = text;
  setTimeout(() => (copied.value = ""), 1500);
}

// ---------------------------------------------------------------- walkthrough
// highlighted at build time by Shiki (see walkthrough.data.ts)
import { data as steps } from "./walkthrough.data";
const step = ref(0);

// ---------------------------------------------------------------- batteries
const plugins = [
  ["Dialog", "/guide/plugins"], ["Notification", "/guide/plugins"], ["File system", "/guide/plugins"],
  ["Shell", "/guide/plugins"], ["Updater", "/distribute/updates"], ["Clipboard", "/guide/plugins"],
  ["Global shortcut", "/guide/plugins"], ["Autostart", "/guide/plugins"], ["Deep link", "/guide/plugins"],
  ["HTTP", "/guide/plugins"], ["Window state", "/guide/plugins"], ["Single instance", "/guide/plugins"],
  ["Store", "/guide/store"], ["SQLite", "/guide/sql"], ["Keyring", "/reference/python/pytauri_utils.keyring"],
  ["Logging", "/reference/python/pytauri_utils.log"],
];
const frameworks = ["Vanilla", "React", "Vue", "Svelte", "Solid", "Preact"];

// ---------------------------------------------------------------- orbits
// Our logo is two interlocking rings: a blue (Python) and a yellow comet orbit the
// wordmark on two crossed ellipses, and their trails draw the rings.
// Perf: orbit points precomputed per resize, rings and glows pre-rendered, no
// shadowBlur, paused when the hero is off-screen or the tab is hidden.
const canvas = ref<HTMLCanvasElement>();
let stop = () => {};

onMounted(() => {
  const c = canvas.value!;
  const ctx = c.getContext("2d", { alpha: true })!;
  const reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const N = 240; // points per orbit
  const TRAIL = 36; // trail segments (3/4 of a turn)
  const comets = [
    { rgb: "90,159,212", phase: 0, tilt: -0.22, dx: -0.06, pts: new Float32Array(N * 2), sprite: null as HTMLCanvasElement | null },
    { rgb: "255,212,59", phase: N / 2, tilt: 0.22, dx: 0.06, pts: new Float32Array(N * 2), sprite: null as HTMLCanvasElement | null },
  ];
  const dust = Array.from({ length: 40 }, () => ({
    a: Math.random() * Math.PI * 2, r: 0.6 + Math.random() * 0.8,
    s: 0.00015 + Math.random() * 0.0003, size: Math.random() * 1.4 + 0.4,
  }));
  let w = 0, h = 0, rx = 0, ry = 0;
  const rings = document.createElement("canvas");

  const glowSprite = (rgb: string) => {
    const g = document.createElement("canvas");
    g.width = g.height = 64;
    const x = g.getContext("2d")!;
    const grad = x.createRadialGradient(32, 32, 0, 32, 32, 32);
    grad.addColorStop(0, "rgba(255,255,255,1)");
    grad.addColorStop(0.18, `rgba(${rgb},0.9)`);
    grad.addColorStop(1, `rgba(${rgb},0)`);
    x.fillStyle = grad;
    x.fillRect(0, 0, 64, 64);
    return g;
  };
  for (const k of comets) k.sprite = glowSprite(k.rgb);

  const resize = () => {
    const dpr = Math.min(devicePixelRatio, 1.5);
    w = c.clientWidth; h = c.clientHeight;
    c.width = rings.width = Math.round(w * dpr);
    c.height = rings.height = Math.round(h * dpr);
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    rx = Math.min(w * 0.36, 440); ry = Math.min(h * 0.34, 120);
    const r = rings.getContext("2d")!;
    r.setTransform(dpr, 0, 0, dpr, 0, 0);
    for (const k of comets) {
      const cos = Math.cos(k.tilt), sin = Math.sin(k.tilt), cx = w / 2 + w * k.dx, cy = h / 2;
      for (let n = 0; n < N; n++) {
        const a = (n / N) * Math.PI * 2, x = Math.cos(a) * rx, y = Math.sin(a) * ry;
        k.pts[n * 2] = cx + x * cos - y * sin;
        k.pts[n * 2 + 1] = cy + x * sin + y * cos;
      }
      r.beginPath();
      for (let n = 0; n <= N; n++) r.lineTo(k.pts[(n % N) * 2], k.pts[(n % N) * 2 + 1]);
      r.strokeStyle = `rgba(${k.rgb},0.08)`;
      r.lineWidth = 1;
      r.stroke();
    }
  };
  resize();

  let raf = 0, running = false, visible = true;
  const frame = (t: number) => {
    ctx.clearRect(0, 0, w, h);
    ctx.drawImage(rings, 0, 0, w, h);

    ctx.fillStyle = "rgba(200,215,235,0.3)";
    for (const d of dust) {
      const a = d.a + t * d.s;
      ctx.fillRect(w / 2 + Math.cos(a) * rx * d.r, h / 2 + Math.sin(a) * ry * d.r, d.size, d.size);
    }

    const head = (t * 0.0009 * N) / (Math.PI * 2);
    ctx.lineCap = "round";
    for (const k of comets) {
      const at = (n: number) => (((Math.floor(n) % N) + N) % N) * 2;
      const h0 = head + k.phase, step = (N * 0.75) / TRAIL;
      // two passes: a wide faint glow, then the bright core (cheap fake bloom)
      for (const [width, alpha] of [[9, 0.22], [2.4, 1]]) {
        for (let n = 0; n < TRAIL; n++) {
          const f = 1 - n / TRAIL, p1 = at(h0 - n * step), p2 = at(h0 - (n + 1) * step);
          ctx.beginPath();
          ctx.moveTo(k.pts[p1], k.pts[p1 + 1]);
          ctx.lineTo(k.pts[p2], k.pts[p2 + 1]);
          ctx.strokeStyle = `rgba(${k.rgb},${alpha * f * f})`;
          ctx.lineWidth = width * (0.4 + f);
          ctx.stroke();
        }
      }
      const p = at(h0);
      ctx.drawImage(k.sprite!, k.pts[p] - 26, k.pts[p + 1] - 26, 52, 52);
    }
    if (running) raf = requestAnimationFrame(frame);
  };

  const update = () => {
    const should = visible && !document.hidden && !reduce;
    if (should && !running) { running = true; raf = requestAnimationFrame(frame); }
    if (!should && running) { running = false; cancelAnimationFrame(raf); }
  };
  const io = new IntersectionObserver(([e]) => { visible = e.isIntersecting; update(); });
  io.observe(c);
  let resizeTimer = 0;
  const onResize = () => { clearTimeout(resizeTimer); resizeTimer = window.setTimeout(() => { resize(); if (!running) frame(performance.now()); }, 150); };
  addEventListener("resize", onResize, { passive: true });
  document.addEventListener("visibilitychange", update);
  frame(performance.now()); // first (or reduced-motion) still frame
  update();
  stop = () => {
    running = false; cancelAnimationFrame(raf); io.disconnect();
    removeEventListener("resize", onResize);
    document.removeEventListener("visibilitychange", update);
  };
});
onBeforeUnmount(() => stop());
</script>

<template>
  <div class="pt-home">
    <!-- hero -->
    <section class="hero">
      <div class="stage">
        <canvas ref="canvas" class="bolts" aria-hidden="true" />
        <h1 class="wordmark" aria-label="PyTauri Next">PYTAURI</h1>
      </div>
      <h2 class="headline">The fastest way to build<br />desktop apps with Python.</h2>
      <p class="sub">
        A tiny native webview, any web frontend, and your app logic in plain async Python.
        Hot reload in dev, installers for macOS, Linux and Windows. No Electron, no Rust.
      </p>
      <button class="cmd" @click="copy(CREATE)" :aria-label="`Copy: ${CREATE}`">
        <span class="dollar">$</span> {{ CREATE }}
        <span class="copy">{{ copied === CREATE ? "copied" : "copy" }}</span>
      </button>
      <div class="actions">
        <a class="btn metal" :href="withBase('/guide/quick-start')">Documentation</a>
        <a class="btn dark" :href="withBase('/reference/python/pytauri')">API Reference</a>
      </div>
    </section>

    <!-- how it works -->
    <section class="block">
      <h2 class="title">One process. No overhead.</h2>
      <div class="flow">
        <div class="node"><b>Your frontend</b><span>React · Vue · Svelte · ...<br />in the system webview</span></div>
        <div class="arrow">pyInvoke() →<br />← events</div>
        <div class="node"><b>Tauri 2</b><span>windows, menus, tray,<br />native plugins</span></div>
        <div class="arrow">PyO3 →<br />← in-process</div>
        <div class="node py"><b>Your Python</b><span>async commands,<br />Pydantic models</span></div>
      </div>
      <p class="note">No Chromium to ship, no local HTTP server, no subprocess: calls go straight to your Python functions.</p>
    </section>

    <!-- walkthrough -->
    <section class="block">
      <h2 class="title">Your first app.</h2>
      <div class="term">
        <div class="tabs" role="tablist">
          <button v-for="(s, i) in steps" :key="s.tab" role="tab" :aria-selected="i === step"
            :class="{ on: i === step }" @click="step = i">{{ s.tab }}</button>
        </div>
        <div class="bar"><i /><i /><i /><span>{{ steps[step].file }}</span></div>
        <div class="code" v-html="steps[step].html" />
      </div>
    </section>

    <!-- batteries -->
    <section class="block">
      <div class="row-head">
        <h2 class="title">Batteries included.</h2>
        <a :href="withBase('/guide/plugins')">Browse plugins →</a>
      </div>
      <div class="grid">
        <a v-for="[name, link] in plugins" :key="name" :href="withBase(link)" class="chip">{{ name }}</a>
        <a :href="withBase('/guide/write-a-plugin')" class="chip more">Write your own →</a>
      </div>
      <div class="fw">
        <span>Any frontend:</span>
        <b v-for="f in frameworks" :key="f">{{ f }}</b>
      </div>
    </section>

    <!-- showcase -->
    <section class="block oss">
      <h2 class="title">Built with it.</h2>
      <p>
        <b>Video Downloader</b>: search, watch and save videos, in Python with yt-dlp and a
        React UI. A 35 MB installer for macOS, Linux and Windows that updates itself in the
        background. Its source is an example of the repository.
      </p>
      <div class="actions">
        <a class="btn metal" href="https://github.com/tsiresymila1/pytauri/releases/latest">Download the app</a>
        <a class="btn dark" href="https://github.com/tsiresymila1/pytauri/tree/main/examples/video-downloader">Read the code</a>
      </div>
    </section>

    <!-- open source -->
    <section class="block oss">
      <h2 class="title">Independent, open source.</h2>
      <p>
        PyTauri Next is Apache-2.0 licensed, a community fork of
        <a href="https://github.com/pytauri/pytauri">pytauri</a> by Sean Wang, built on
        <a href="https://tauri.app">Tauri</a> and <a href="https://pyo3.rs">PyO3</a>.
        A star or a pull request keeps it moving.
      </p>
      <div class="actions">
        <a class="btn metal" href="https://github.com/tsiresymila1/pytauri">Star on GitHub</a>
        <a class="btn dark" :href="withBase('/advanced/contributing')">Contribute</a>
      </div>
    </section>

    <!-- get started -->
    <section class="block end">
      <h2 class="title">Get started.</h2>
      <button class="cmd" @click="copy(CREATE)">
        <span class="dollar">$</span> {{ CREATE }}
        <span class="copy">{{ copied === CREATE ? "copied" : "copy" }}</span>
      </button>
    </section>

    <footer class="foot">
      <div>
        <h3>Guide</h3>
        <a :href="withBase('/guide/quick-start')">Quick Start</a>
        <a :href="withBase('/guide/commands')">Commands</a>
        <a :href="withBase('/guide/plugins')">Plugins</a>
        <a :href="withBase('/distribute/')">Distribute</a>
      </div>
      <div>
        <h3>Reference</h3>
        <a :href="withBase('/reference/cli')">CLI</a>
        <a :href="withBase('/reference/config')">Configuration</a>
        <a :href="withBase('/reference/python/pytauri')">Python API</a>
        <a :href="withBase('/reference/rust')">Rust API</a>
      </div>
      <div>
        <h3>For agents</h3>
        <a :href="withBase('/guide/ai-agents')">Agent skill</a>
        <a href="/skills/pytauri-next/SKILL.md">SKILL.md</a>
        <a href="/llms.txt">llms.txt</a>
      </div>
      <div>
        <h3>Community</h3>
        <a href="https://github.com/tsiresymila1/pytauri">GitHub</a>
        <a href="https://github.com/tsiresymila1/pytauri/issues">Issues</a>
        <a href="https://pypi.org/project/pytauri-next/">PyPI</a>
        <a href="https://www.npmjs.com/package/pytauri-next">npm</a>
      </div>
      <p class="copyright">© 2026 PyTauri Next · Apache-2.0 · Not affiliated with the Tauri project.</p>
    </footer>
  </div>
</template>

<style scoped>
.pt-home {
  --bg: #07080b; --fg: #f4f6fa; --muted: #9aa3b2; --line: #1f2430;
  --blue: #5a9fd4; --yellow: #ffd43b;
  background: radial-gradient(ellipse 80% 50% at 50% 0%, #0d1320 0%, var(--bg) 70%);
  color: var(--fg); min-height: 100vh; overflow: hidden;
}
section { max-width: 1080px; margin: 0 auto; padding: 0 24px; }

/* hero */
.hero { text-align: center; padding-top: 48px; padding-bottom: 96px; }
.stage { position: relative; height: 340px; display: grid; place-items: center; contain: layout style; }
.stage::before { content: ""; position: absolute; inset: 15% 20%; z-index: 0; pointer-events: none;
  background: radial-gradient(ellipse at 45% 50%, rgba(90,159,212,.16), transparent 60%), radial-gradient(ellipse at 60% 50%, rgba(255,212,59,.08), transparent 65%); }
.bolts { z-index: 0; position: absolute; inset: 0 calc(50% - 50vw); width: 100vw; height: 100%; pointer-events: none; }
.wordmark {
  position: relative; z-index: 1; margin: 0; font-size: clamp(64px, 14vw, 184px); line-height: 1;
  font-weight: 900; font-style: italic; letter-spacing: -0.04em;
  background: linear-gradient(180deg, #ffffff 0%, #cfd6e0 45%, #8b94a3 55%, #e8ecf2 100%);
  -webkit-background-clip: text; background-clip: text; color: transparent;
}
.headline { margin: 8px 0 0; border: 0; padding: 0; font-size: clamp(30px, 4.6vw, 54px); line-height: 1.08; font-weight: 600; letter-spacing: -0.035em; color: var(--fg); }
.sub { max-width: 560px; margin: 20px auto 32px; color: var(--muted); font-size: 16px; line-height: 1.6; }

.cmd {
  display: inline-flex; align-items: center; gap: 10px; min-width: 320px;
  padding: 12px 16px; background: #000; border: 1px solid var(--line); color: var(--fg);
  font: 14px var(--vp-font-family-mono); cursor: pointer; text-align: left;
}
.cmd:hover { border-color: #3a4254; }
.dollar { color: var(--muted); }
.copy { margin-left: auto; padding-left: 24px; font-size: 12px; color: var(--muted); }
.actions { display: flex; gap: 12px; justify-content: center; margin-top: 16px; flex-wrap: wrap; }
.btn {
  min-width: 156px; padding: 11px 20px; font: 600 13px var(--vp-font-family-mono);
  text-decoration: none; border: 1px solid #000; letter-spacing: 0.02em; transition: filter .15s;
}
.btn:hover { filter: brightness(1.12); }
.metal { color: #0b0d12; background: linear-gradient(100deg, #9da5b1 0%, #f5f7fa 30%, #b8c0cb 55%, #eef1f5 80%, #a3abb7 100%); box-shadow: inset 0 1px 0 #fff; }
.dark { color: #f4f6fa; background: linear-gradient(100deg, #161a22 0%, #3a404c 35%, #1a1e27 60%, #2c313c 100%); border-color: #2a2f3a; }

/* blocks */
.block { padding-top: 64px; padding-bottom: 64px; text-align: center; }
.title { margin: 0 0 28px; border: 0; padding: 0; font-size: clamp(26px, 3.4vw, 38px); font-weight: 600; letter-spacing: -0.03em; color: var(--fg); }
.row-head { display: flex; flex-direction: column; align-items: center; gap: 0; margin-bottom: 28px; }
.row-head .title { margin-bottom: 8px; }
.row-head a { font-size: 14px; }
.row-head a, .oss p a { color: var(--blue); text-decoration: none; }

.flow { display: grid; grid-template-columns: 1fr auto 1fr auto 1fr; gap: 12px; align-items: center; }
.node { border: 1px solid var(--line); background: #0c0f15; padding: 22px; display: grid; gap: 6px; }
.node b { font-size: 16px; }
.node span { color: var(--muted); font-size: 13px; line-height: 1.5; }
.node.py { border-color: rgba(255, 212, 59, 0.35); box-shadow: 0 0 40px rgba(255, 212, 59, 0.06); }
.arrow { color: var(--muted); font: 12px var(--vp-font-family-mono); text-align: center; line-height: 1.8; }
.note { color: var(--muted); margin-top: 20px; font-size: 15px; }
.flow, .term { text-align: left; }
@media (max-width: 760px) { .flow { grid-template-columns: 1fr; } .arrow { transform: rotate(90deg); padding: 8px 0; } }

.term { border: 1px solid var(--line); background: #05060a; }
.tabs { display: flex; overflow-x: auto; border-bottom: 1px solid var(--line); }
.tabs button { padding: 12px 18px; color: var(--muted); font: 13px var(--vp-font-family-mono); border-bottom: 2px solid transparent; }
.tabs button.on { color: var(--fg); border-bottom-color: var(--yellow); }
.tabs button:hover { color: var(--fg); }
.bar { display: flex; align-items: center; gap: 6px; padding: 10px 16px; color: var(--muted); font: 12px var(--vp-font-family-mono); }
.bar i { width: 10px; height: 10px; border-radius: 50%; background: #2a2f3a; }
.bar span { margin-left: 10px; }
.code { min-height: 330px; }
.code :deep(pre) { margin: 0; padding: 8px 20px 24px; overflow-x: auto; background: transparent !important; font: 14px/1.75 var(--vp-font-family-mono); }
.code :deep(code) { font-family: inherit; }
.code :deep(.line.out), .code :deep(.line.out span) { color: #7d8797 !important; }
/* nudge the GitHub theme towards our palette: keywords blue, strings yellow */
.code :deep(span[style*="#FF7B72"]) { color: #79b8ff !important; }
.code :deep(span[style*="#A5D6FF"]) { color: #ffd43b !important; }

.grid { display: flex; flex-wrap: wrap; justify-content: center; gap: 8px; max-width: 980px; margin: 0 auto; }
.chip { flex: 0 0 180px; background: #0a0c11; border: 1px solid var(--line); border-radius: 6px; padding: 16px; text-align: left; color: var(--fg); text-decoration: none; font-size: 14px; transition: background .15s; }
.chip:hover { background: #121621; border-color: #3a4254; color: var(--yellow); }
.chip.more { color: var(--blue); }
.fw { display: flex; flex-wrap: wrap; justify-content: center; gap: 10px 22px; margin-top: 28px; color: var(--muted); font-size: 14px; }
.fw b { color: var(--fg); font-weight: 500; }

.oss p { color: var(--muted); max-width: 620px; margin: 0 auto; line-height: 1.7; }
.oss .actions { margin-top: 24px; }
.end { text-align: center; padding-bottom: 96px; }

.foot {
  max-width: 1080px; margin: 0 auto; padding: 48px 24px 40px; border-top: 1px solid var(--line);
  display: grid; grid-template-columns: repeat(4, 1fr); gap: 24px;
}
.foot h3 { margin: 0 0 12px; font-size: 13px; color: var(--fg); }
.foot a { display: block; color: var(--muted); font-size: 14px; line-height: 2; text-decoration: none; }
.foot a:hover { color: var(--fg); }
.copyright { grid-column: 1 / -1; color: #5d6676; font-size: 12px; margin-top: 24px; }
@media (max-width: 640px) { .foot { grid-template-columns: 1fr 1fr; } }
</style>
