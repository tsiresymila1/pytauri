<script setup lang="ts">
// Drawn at the size of a real screen; scene.ts lays it on the glass of a device.
import { computed, ref } from "vue";
import { clock, house, load, now, sun, used, WEEK } from "./helio";

const props = defineProps<{ device: "desktop" | "android" | "ios"; os?: string; open: boolean }>();
const phone = props.device !== "desktop";
const pages = [
  { id: "today", name: "Today", icon: "M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8M12 2v2M12 20v2M2 12h2M20 12h2M5 5l1.4 1.4M17.6 17.6L19 19M5 19l1.4-1.4M17.6 6.4L19 5" },
  { id: "history", name: "History", icon: "M5 20v-8M12 20V4M19 20v-5" },
  { id: "devices", name: "Devices", icon: "M9 2v5M15 2v5M6 7h12v4a6 6 0 0 1-12 0zM12 17v5" },
  { id: "settings", name: "Settings", icon: "M4 7h8M18 7h2M4 17h2M12 17h8M15 4a3 3 0 1 0 0 6 3 3 0 0 0 0-6M9 14a3 3 0 1 0 0 6 3 3 0 0 0 0-6" },
];
const page = ref(props.device === "android" ? "devices" : "today");

// --- the day: a chart of 100 x 100, stretched ---
const TOP = 6.2;
const X = (h: number) => (h / 24) * 100, Y = (kw: number) => 100 - (kw / TOP) * 100;
const path = (f: (h: number) => number) =>
  Array.from({ length: 97 }, (_, i) => `${i ? "L" : "M"}${X(i / 4).toFixed(2)} ${Y(f(i / 4)).toFixed(2)}`).join("");
const sunPath = path(sun);
const homePath = computed(() => path(load));
const pointed = ref<number>();
const shown = computed(() => pointed.value ?? house.hour);
const time = (h: number) => `${String(Math.floor(h)).padStart(2, "0")}:${String(Math.floor((h % 1) * 60)).padStart(2, "0")}`;
function point(e: PointerEvent) {
  pointed.value = Math.min(23.9, Math.max(0, (e.offsetX / (e.currentTarget as HTMLElement).clientWidth) * 24));
}

const own = computed(() => Math.min(1, now.value.roof / Math.max(0.1, now.value.home)));
const turn = (r: number, share: number) => `${2 * Math.PI * r * Math.min(1, share)} 999`;
const hello = computed(() => (house.hour < 12 ? "Good morning" : house.hour < 18 ? "Good afternoon" : "Good evening"));
const word = computed(() =>
  now.value.extra > 0 ? (house.battery < 100 ? "Charging the battery" : "Selling what is left") : house.battery > 12 ? "On the battery" : "On the grid");
const kw = (n: number) => n.toFixed(1);
</script>

<template>
  <div class="helio" :class="[device, { open }]">
    <div class="ui">
      <!-- the system around the app -->
      <div v-if="!phone" class="bar" :class="os">
        <template v-if="os === 'macos'"><i class="r" /><i class="y" /><i class="g" /></template>
        <span>Helio</span>
        <svg v-if="os === 'windows'" class="win" viewBox="0 0 120 20"><path d="M10 10h11M54 5h10v10H54zM97 5l10 10M107 5L97 15" /></svg>
        <svg v-if="os === 'linux'" class="gnome" viewBox="0 0 20 20"><circle cx="10" cy="10" r="10" /><path d="M7 7l6 6M13 7l-6 6" /></svg>
      </div>
      <div v-else class="status">
        <b>{{ clock }}</b><span class="hole" />
        <svg viewBox="0 0 46 14"><path d="M1 12v-3M5 12V7M9 12V4M13 12V2" /><rect x="22" y="2.5" width="19" height="9.5" rx="3" /><rect class="full" x="24" y="4.5" width="13" height="5.5" rx="1.5" /><path d="M43.5 6v2.5" /></svg>
      </div>

      <nav>
        <div v-if="!phone" class="brand"><svg viewBox="0 0 34 34"><circle cx="13" cy="13" r="8" /><circle cx="21" cy="21" r="8" /></svg>Helio</div>
        <button v-for="p in pages" :key="p.id" tabindex="-1" :class="{ on: p.id === page }" @click="page = p.id">
          <span><svg class="icon" viewBox="0 0 24 24"><path :d="p.icon" /></svg></span>{{ p.name }}
        </button>
        <div v-if="!phone" class="battery">
          <small>Battery</small><b>{{ Math.round(house.battery) }}%</b>
          <div class="level"><i :style="{ width: house.battery + '%' }" /></div>
        </div>
      </nav>

      <main :key="page">
        <template v-if="page === 'today'">
          <header>
            <div><h3>{{ phone ? "Today" : `${hello}, Ada` }}</h3><p>{{ word }}</p></div>
            <div v-if="!phone" class="clock">{{ clock }}</div>
          </header>

          <section class="rings card">
            <svg viewBox="0 0 200 200">
              <circle class="track" cx="100" cy="100" r="88" /><circle class="track" cx="100" cy="100" r="66" />
              <circle class="sun" cx="100" cy="100" r="88" :stroke-dasharray="turn(88, now.roof / 5.4)" />
              <circle class="home" cx="100" cy="100" r="66" :stroke-dasharray="turn(66, now.home / 5.4)" />
            </svg>
            <div><b>{{ kw(now.roof) }}</b><small>kW from the sun</small></div>
          </section>

          <section class="chart card">
            <div class="legend">
              <span class="sun">Sun <b>{{ kw(sun(shown)) }} kW</b></span><span class="home">House <b>{{ kw(load(shown)) }} kW</b></span>
              <em>{{ pointed === undefined ? "Now" : time(shown) }}</em>
            </div>
            <div class="plot" @pointermove="point" @pointerleave="pointed = undefined">
              <svg viewBox="0 0 100 100" preserveAspectRatio="none">
                <defs>
                  <linearGradient :id="`s${device}`" x2="0" y2="1"><stop stop-color="#ffd43b" stop-opacity=".45" /><stop offset="1" stop-color="#ffd43b" stop-opacity="0" /></linearGradient>
                  <linearGradient :id="`h${device}`" x2="0" y2="1"><stop stop-color="#5fb0f2" stop-opacity=".4" /><stop offset="1" stop-color="#5fb0f2" stop-opacity="0" /></linearGradient>
                  <clipPath :id="`p${device}`"><rect y="-5" height="110" :width="X(house.hour)" /></clipPath>
                </defs>
                <path class="grid" d="M0 25H100M0 50H100M0 75H100M0 100H100" />
                <path class="line sun next" :d="sunPath" /><path class="line home next" :d="homePath" />
                <g :clip-path="`url(#p${device})`">
                  <path :fill="`url(#h${device})`" :d="homePath + 'V100H0Z'" /><path :fill="`url(#s${device})`" :d="sunPath + 'V100H0Z'" />
                  <path class="line home" :d="homePath" /><path class="line sun" :d="sunPath" />
                </g>
              </svg>
              <u :style="{ left: X(shown) + '%' }" />
              <i class="sun" :style="{ left: X(shown) + '%', top: Y(sun(shown)) + '%' }" />
              <i class="home" :style="{ left: X(shown) + '%', top: Y(load(shown)) + '%' }" />
            </div>
            <div class="hours"><span v-for="h in ['00', '06', '12', '18', '24']" :key="h">{{ h }}</span></div>
          </section>

          <section class="tiles">
            <div class="card"><small>House</small><b>{{ kw(now.home) }} <em>kW</em></b></div>
            <div class="card"><small>{{ now.extra >= 0 ? "Left over" : "Missing" }}</small><b :class="now.extra >= 0 ? 'plus' : 'minus'">{{ kw(Math.abs(now.extra)) }} <em>kW</em></b></div>
            <div class="card"><small>Own energy</small><b>{{ Math.round(own * 100) }}<em>%</em></b></div>
          </section>
        </template>

        <template v-else-if="page === 'history'">
          <header><div><h3>This week</h3><p>186 kWh from the sun</p></div></header>
          <section class="week card">
            <div v-for="d in WEEK" :key="d.day"><span><i class="sun" :style="{ height: d.sun * 2.8 + '%' }" /><i class="home" :style="{ height: d.home * 2.8 + '%' }" /></span><small>{{ d.day }}</small></div>
          </section>
          <section class="tiles">
            <div class="card"><small>Sold</small><b class="plus">41 <em>kWh</em></b></div>
            <div class="card"><small>Bought</small><b>7 <em>kWh</em></b></div>
            <div class="card"><small>Best day</small><b>Sat</b></div>
          </section>
        </template>

        <template v-else-if="page === 'devices'">
          <header><div><h3>Devices</h3><p>{{ kw(used) }} kW in use</p></div></header>
          <section class="devices">
            <button v-for="d in house.devices" :key="d.name" tabindex="-1" class="card" :class="{ on: d.on }" @click="d.on = !d.on">
              <span class="pic"><svg class="icon" viewBox="0 0 24 24"><path :d="d.icon" /></svg></span>
              <span class="what"><b>{{ d.name }}</b><small>{{ d.on ? `${kw(d.power)} kW` : d.place }}</small></span><i class="switch" />
            </button>
          </section>
          <section v-if="phone" class="card cell">
            <small>Battery</small><b>{{ Math.round(house.battery) }}%</b><div class="level"><i :style="{ width: house.battery + '%' }" /></div>
          </section>
        </template>

        <template v-else>
          <header><div><h3>Settings</h3><p>Ada's house</p></div></header>
          <section class="devices list">
            <button v-for="s in house.settings" :key="s.name" tabindex="-1" class="card" :class="{ on: s.on }" @click="s.on = !s.on">
              <span class="what"><b>{{ s.name }}</b></span><i class="switch" />
            </button>
          </section>
        </template>
      </main>
      <div v-if="phone" class="handle" />
    </div>
    <!-- what an app shows while it opens -->
    <div class="splash"><svg viewBox="0 0 34 34"><circle cx="13" cy="13" r="8" /><circle cx="21" cy="21" r="8" /></svg></div>
  </div>
</template>

<style scoped>
.helio {
  --sun: #ffd43b; --home: #5fb0f2; --text: #f3f6fb; --quiet: #8d99ae; --line: rgba(165, 195, 240, .11);
  position: relative; overflow: hidden; background: #06080d; color: var(--text); text-align: left;
  font: 500 15px/1.35 var(--vp-font-family-base); -webkit-font-smoothing: antialiased; user-select: none; -webkit-user-select: none; cursor: default;
}
.desktop { width: 900px; height: 548px; border-radius: 12px; }
.android, .ios { width: 330px; height: 690px; }
.android { border-radius: 40px; }
.ios { border-radius: 54px; }
.helio button { all: unset; box-sizing: border-box; cursor: pointer; }
.helio h3 { all: unset; display: block; font-size: 27px; font-weight: 650; letter-spacing: -.03em; line-height: 1.15; }
.helio p { margin: 3px 0 0; color: var(--quiet); font-size: 15px; line-height: 1.3; }
small { color: var(--quiet); font-size: 13.5px; }
b { font-weight: 650; font-variant-numeric: tabular-nums; }
em { font-style: normal; color: var(--quiet); font-weight: 500; }
.icon { width: 21px; height: 21px; fill: none; stroke: currentColor; stroke-width: 1.9; stroke-linecap: round; stroke-linejoin: round; display: block; }
.card { border: 1px solid var(--line); border-radius: 18px; background: linear-gradient(180deg, #141b29, #0e131e); box-shadow: inset 0 1px 0 rgba(200, 220, 255, .06); }

.ui { position: absolute; inset: 0; display: grid; opacity: 0; transform: scale(.96); transition: opacity .5s .15s, transform .7s .15s cubic-bezier(.2, .8, .2, 1); }
.open .ui { opacity: 1; transform: none; }
.splash { position: absolute; inset: 0; display: grid; place-items: center; pointer-events: none; transition: opacity .35s, transform .5s; }
.splash svg { width: 92px; }
.splash circle, .brand circle { fill: none; stroke-width: 4.2; }
.splash circle:first-child, .brand circle:first-child { stroke: var(--home); }
.splash circle:last-child, .brand circle:last-child { stroke: var(--sun); }
.open .splash { opacity: 0; transform: scale(1.4); }
main { min-width: 0; min-height: 0; animation: page .35s cubic-bezier(.2, .8, .2, 1); }
@keyframes page { from { opacity: 0; transform: translateY(8px); } }
@media (prefers-reduced-motion: reduce) { main { animation: none; } .helio * { transition: none !important; } }
header { display: flex; justify-content: space-between; align-items: center; }

/* --- computer --- */
.desktop .ui { grid: 38px 1fr / 186px 1fr; background: radial-gradient(90% 70% at 75% 0%, rgba(255, 212, 59, .07), transparent 60%); }
.bar { grid-column: 1 / -1; position: relative; display: flex; align-items: center; gap: 8px; padding: 0 14px; border-bottom: 1px solid var(--line); background: #0a0e17; }
.bar i { width: 12px; height: 12px; border-radius: 50%; }
.r { background: #ff5f57; } .y { background: #febc2e; } .g { background: #28c840; }
.bar span { position: absolute; inset: 0; display: grid; place-items: center; color: var(--quiet); font-size: 14px; }
.bar.windows span { place-items: center start; padding-left: 16px; }
.bar svg { margin-left: auto; height: 20px; fill: none; stroke: #c9d2e0; stroke-width: 1.2; }
.gnome circle { fill: #232c3d; stroke: none; }
.desktop nav { display: flex; flex-direction: column; gap: 4px; padding: 16px 12px 14px; border-right: 1px solid var(--line); background: #080b13; }
.brand { display: flex; align-items: center; gap: 9px; padding: 0 8px 14px; font-size: 19px; font-weight: 650; letter-spacing: -.02em; }
.brand svg { width: 30px; }
.desktop nav button { display: flex; align-items: center; gap: 11px; padding: 10px 12px; border-radius: 11px; color: var(--quiet); font-size: 15.5px; transition: background .15s, color .15s; }
.desktop nav button:hover { color: var(--text); background: rgba(140, 170, 220, .07); }
.desktop nav button.on { color: var(--text); background: rgba(140, 175, 235, .13); }
nav button.on .icon { color: var(--sun); }
.battery { margin-top: auto; display: grid; grid-template-columns: 1fr auto; align-items: baseline; gap: 8px; padding: 0 10px; }
.level { grid-column: 1 / -1; height: 7px; border-radius: 9px; background: #1d2636; overflow: hidden; }
.level i { display: block; height: 100%; border-radius: 9px; background: linear-gradient(90deg, var(--home), var(--sun)); transition: width 1s linear; }
.desktop main { display: grid; grid: auto 1fr auto / 1fr 232px; gap: 14px; padding: 20px 22px; }
.desktop header { grid-column: 1 / -1; }
.clock { font-size: 27px; font-weight: 500; letter-spacing: -.02em; color: var(--quiet); font-variant-numeric: tabular-nums; }
.desktop .chart { grid-area: 2 / 1; }
.desktop .rings { grid-area: 2 / 2; }
.desktop .tiles { grid-column: 1 / -1; }

/* --- phones --- */
.android .ui, .ios .ui { grid: 58px 1fr auto 24px / 1fr; background: radial-gradient(90% 40% at 50% 14%, rgba(255, 212, 59, .10), transparent 70%); }
.android .ui { grid-template-rows: 46px 1fr auto 20px; background: radial-gradient(90% 40% at 50% 0%, rgba(95, 176, 242, .14), transparent 70%); }
.status { position: relative; display: flex; justify-content: space-between; align-items: center; padding: 8px 26px 0 32px; font-size: 16px; }
.android .status { padding: 4px 22px 0 24px; font-size: 14.5px; }
.status svg { width: 58px; fill: none; stroke: var(--text); stroke-width: 2; stroke-linecap: round; }
.status rect { stroke-width: 1; opacity: .8; } .status .full { fill: var(--text); stroke: none; }
.hole { position: absolute; left: 50%; top: 13px; width: 98px; height: 29px; margin-left: -49px; border-radius: 20px; background: #000; }
.android .hole { top: 13px; width: 20px; height: 20px; margin-left: -10px; box-shadow: 0 0 0 1px #10141d; }
.android main, .ios main { display: flex; flex-direction: column; gap: 12px; padding: 12px 18px; }
.android h3, .ios h3 { font-size: 32px; }
.android nav, .ios nav { display: flex; order: 3; }
.android nav button, .ios nav button { flex: 1; display: grid; justify-items: center; gap: 3px; color: var(--quiet); font-size: 12px; }
.android nav .icon, .ios nav .icon { width: 24px; height: 24px; }
.ios nav { margin: 0 16px; padding: 9px 4px; border: 1px solid var(--line); border-radius: 30px; background: rgba(28, 37, 55, .92); }
.ios nav button.on { color: var(--text); }
.android nav { padding: 8px 6px 2px; border-top: 1px solid var(--line); background: #0a0e17; }
.android nav span { padding: 4px 18px; border-radius: 20px; transition: background .2s; }
.android nav button.on { color: var(--text); }
.android nav button.on span { background: rgba(255, 212, 59, .17); }
.handle { order: 4; align-self: center; justify-self: center; width: 122px; height: 5px; border-radius: 9px; background: #dfe5ee; }
.android .ui { background-color: #06080d; }
.android .handle { width: 96px; height: 4px; }
.android nav + * , .ios main { order: 2; }
.android main { order: 2; }

/* --- the parts --- */
.rings { position: relative; display: grid; place-items: center; }
.rings svg { width: 184px; transform: rotate(-90deg); }
.ios .rings, .android .rings { border: 0; background: none; box-shadow: none; }
.ios .rings svg, .android .rings svg { width: 176px; }
.ios .rings b, .android .rings b { font-size: 42px; }
.rings circle { fill: none; stroke-width: 15; stroke-linecap: round; transition: stroke-dasharray 1s linear; }
.rings .track { stroke: #1a2231; } .rings .sun { stroke: var(--sun); } .rings .home { stroke: var(--home); }
.rings > div { position: absolute; display: grid; justify-items: center; }
.rings b { font-size: 46px; line-height: 1; letter-spacing: -.05em; }
.rings small { margin-top: 5px; font-size: 12.5px; max-width: 80px; text-align: center; line-height: 1.2; }
.chart { display: flex; flex-direction: column; padding: 14px 18px 10px; min-height: 0; }
.legend { display: flex; gap: 16px; font-size: 14.5px; color: var(--quiet); white-space: nowrap; }
.legend b { color: var(--text); }
.legend span::before { content: ""; display: inline-block; width: 9px; height: 9px; margin-right: 7px; border-radius: 50%; background: var(--sun); }
.legend .home::before { background: var(--home); }
.legend em { margin-left: auto; }
.plot { position: relative; flex: 1; min-height: 70px; margin: 12px 0 6px; cursor: crosshair; }
.plot svg { position: absolute; inset: 0; width: 100%; height: 100%; overflow: visible; pointer-events: none; }
.plot path { vector-effect: non-scaling-stroke; }
.grid { stroke: rgba(160, 190, 235, .09); stroke-width: 1; }
.line { fill: none; stroke-width: 3; stroke-linejoin: round; }
.line.sun { stroke: var(--sun); } .line.home { stroke: var(--home); }
.next { stroke-width: 2; stroke-dasharray: 2 6; stroke-linecap: round; opacity: .55; }
.plot u { position: absolute; top: 0; bottom: 0; width: 1px; background: rgba(200, 220, 255, .28); pointer-events: none; }
.plot i { position: absolute; width: 13px; height: 13px; margin: -6.5px; border: 3px solid #0e131e; border-radius: 50%; box-sizing: content-box; margin: -9.5px; pointer-events: none; }
.plot i.sun { background: var(--sun); box-shadow: 0 0 14px rgba(255, 212, 59, .7); } .plot i.home { background: var(--home); box-shadow: 0 0 12px rgba(95, 176, 242, .6); }
.hours { display: flex; justify-content: space-between; color: var(--quiet); font-size: 12.5px; }
.ios .legend em, .android .legend em { display: none; }
.ios .chart, .android .chart { flex: 1; padding: 13px 15px 9px; }
.ios .legend, .android .legend { gap: 12px; font-size: 13.5px; }
.tiles { display: grid; grid-template-columns: repeat(3, 1fr); gap: 12px; }
.tiles > div { display: grid; gap: 2px; padding: 11px 16px; }
.tiles b { font-size: 23px; letter-spacing: -.03em; }
.tiles em { font-size: 14px; letter-spacing: 0; }
.plus { color: var(--sun); } .minus { color: var(--home); }
.ios .tiles, .android .tiles { grid-template-columns: 1fr 1fr; gap: 10px; }
.ios .tiles > div, .android .tiles > div { padding: 8px 14px; }
.ios .tiles b, .android .tiles b { font-size: 21px; }
.ios .tiles > :nth-child(3), .android .tiles > :nth-child(3) { display: none; }
.week { display: flex; gap: 6px; padding: 20px 14px 12px; flex: 1; }
.desktop .week { grid-column: 1 / -1; padding: 22px 30px 12px; }
.week > div { flex: 1; display: grid; grid-template-rows: 1fr auto; justify-items: center; gap: 8px; }
.week span { display: flex; align-items: flex-end; gap: 4px; }
.week i { width: 11px; border-radius: 6px; background: linear-gradient(180deg, var(--sun), #c99a12); }
.week i.home { background: linear-gradient(180deg, var(--home), #2c6da6); }
.desktop .week i { width: 20px; }
.devices { display: grid; gap: 10px; align-content: start; }
.desktop .devices { grid: auto / 1fr 1fr; grid-column: 1 / -1; gap: 14px; }
.desktop .devices.list { grid: auto / 1fr; }
.helio .devices button { display: flex; align-items: center; gap: 13px; padding: 13px 15px; border: 1px solid var(--line); }
.helio .devices button.card { border-radius: 18px; background: linear-gradient(180deg, #141b29, #0e131e); }
.pic { display: grid; place-items: center; width: 42px; height: 42px; border-radius: 13px; background: #1b2434; color: var(--quiet); transition: .2s; }
.on .pic { background: rgba(255, 212, 59, .16); color: var(--sun); }
.what { flex: 1; display: grid; min-width: 0; }
.what b { font-weight: 600; font-size: 16px; }
.switch { position: relative; flex: none; width: 48px; height: 28px; border-radius: 20px; background: #263145; transition: background .2s; }
.switch::after { content: ""; position: absolute; top: 3px; left: 3px; width: 22px; height: 22px; border-radius: 50%; background: #fff; transition: transform .25s cubic-bezier(.3, 1.4, .5, 1); }
.on .switch { background: #3b93df; }
.on .switch::after { transform: translateX(20px); }
.cell { display: grid; grid-template-columns: 1fr auto; align-items: baseline; gap: 9px; padding: 14px 16px; }
</style>
