// The sun of a day at the place of the building. Python computes it, the page moves it.
import type { Building } from "../building";
import * as api from "../client/apiClient";
import { sunDirection } from "../scene/environment";
import type { Viewer } from "../scene/viewer";
import { byId } from "../ui/dom";
import { fill } from "../ui/fluid";

const PARIS = { name: "Paris (the file does not say)", latitude: 48.85, longitude: 2.35, north: 0 };
const DAY_SECONDS = 9; // how long a day lasts when it is played
const START = 14.5; // hours

type Day = Awaited<ReturnType<typeof api.sunDay>>;

export class SunPanel {
  private readonly viewer: Viewer;
  private readonly date = byId<HTMLInputElement>("sun-date");
  private readonly slider = byId<HTMLInputElement>("sun-hour");
  private site: { name: string; latitude: number; north: number } = PARIS;
  private day: Day | null = null;
  private playing = false;

  constructor(viewer: Viewer) {
    this.viewer = viewer;
    this.date.value = `${new Date().getFullYear()}-06-21`;
    this.slider.value = String(START);
    this.date.onchange = () => void this.load();
    this.slider.oninput = () => this.place();
    byId("sun-play").onclick = () => this.play();
  }

  async show(building: Building | null) {
    this.site = building?.site ?? PARIS;
    byId("sun-place").textContent = this.site.name;
    await this.load();
  }

  /** Solar time. */
  get hour() {
    return Number(this.slider.value);
  }

  set hour(value: number) {
    this.slider.value = String(value);
    this.place();
  }

  /** `day`: "2026-06-21". */
  async setDay(day: string) {
    this.date.value = day;
    await this.load();
  }

  private async load() {
    if (!this.date.value) return;
    this.day = await api.sunDay({ latitude: this.site.latitude, day: this.date.value });
    this.place();
  }

  private place() {
    fill(this.slider);
    if (!this.day) return;
    const { positions, sunrise, sunset } = this.day;
    const { hour } = this;
    const at = (hour / 24) * (positions.length - 1);
    const [a, b] = [
      positions[Math.floor(at)],
      positions[Math.min(positions.length - 1, Math.ceil(at))],
    ];
    const [from, to] = [a, b].map((p) => sunDirection(p.azimuth, p.altitude, this.site.north));
    this.viewer.environment.setSun(from.lerp(to, at % 1).normalize());
    this.viewer.redraw();
    byId("sun-time").textContent = clock(hour);
    byId("sun-altitude").textContent =
      `${(a.altitude + (b.altitude - a.altitude) * (at % 1)).toFixed(0)}°`;
    byId("sun-rise").textContent = sunrise === null ? "none" : clock(sunrise);
    byId("sun-set").textContent = sunset === null ? "none" : clock(sunset);
  }

  /** From sunrise to sunset. */
  private play() {
    if (this.playing) return;
    this.playing = true;
    const { sunrise, sunset } = this.day ?? { sunrise: null, sunset: null };
    const [from, to] = [sunrise ?? 0, sunset ?? 24];
    const start = performance.now();
    const step = () => {
      const t = (performance.now() - start) / 1000 / DAY_SECONDS;
      this.hour = from + (to - from) * Math.min(1, t);
      if (t < 1) requestAnimationFrame(step);
      else this.playing = false;
    };
    step();
  }
}

export function clock(hour: number) {
  const minutes = Math.round(hour * 60);
  return `${Math.floor(minutes / 60)}:${String(minutes % 60).padStart(2, "0")}`;
}
