// Keeps what was added to each building, without asking.
import * as THREE from "three/webgpu";
import * as api from "./client/apiClient";
import type { CameraPath } from "./scene/cameraPath";
import type { Objects } from "./scene/objects";
import type { Painter } from "./scene/painter";
import { placed } from "./scene/placed";
import type { Shaper } from "./scene/shaper";
import type { Ground } from "./scene/environment";
import type { Kind } from "./scene/weather";
import type { Visibility } from "./visibility";

type Saved = Awaited<ReturnType<typeof api.projectLoad>>;
type Point = [number, number, number];

export type Parts = {
  objects: Objects;
  painter: Painter;
  shaper: Shaper;
  visibility: Visibility;
  path: CameraPath;
  weather: {
    kind: Kind;
    strength: number;
    ground: Ground;
    set(kind: Kind, strength: number): void;
  };
  /** The GUID of each element. */
  guids: string[];
};

const CALM = 600; // milliseconds without a change before writing
const point = (v: THREE.Vector3) => v.toArray() as Point;
const vector = (p: unknown[]) => new THREE.Vector3(...(p as Point));

export class Project {
  private readonly parts: Parts;
  private readonly onError: (e: unknown) => void;
  private source: string | null = null;
  private timer = 0;

  constructor(parts: Parts, onError: (e: unknown) => void) {
    this.parts = parts;
    this.onError = onError;
  }

  /** One file with the building and all that was changed. */
  saveAs(path: string) {
    if (!this.source) throw new Error("no building is open");
    return api.projectSaveAs({ path, source: this.source, project: this.content() });
  }

  /** Bring back what was added to this file. */
  async open(source: string) {
    this.source = null; // nothing is written while it is read
    const saved = await api.projectLoad({ source });
    await this.restore(saved);
    this.source = source;
  }

  /** Something changed. */
  touch() {
    const { source } = this;
    if (!source) return;
    clearTimeout(this.timer);
    this.timer = window.setTimeout(() => void this.write(source), CALM);
  }

  /** Before another file is opened. */
  async close() {
    if (this.timer && this.source) await this.write(this.source);
    this.source = null;
  }

  private async write(source: string) {
    clearTimeout(this.timer);
    this.timer = 0;
    try {
      await api.projectSave({ source, project: this.content() });
    } catch (e) {
      this.onError(e);
    }
  }

  private content(): Saved {
    const { objects, painter, shaper, visibility, path, weather, guids } = this.parts;
    return {
      objects: objects.all.map(({ kind, position, turn, size, power, warmth, way }) => ({
        kind,
        position: point(position),
        turn,
        size: point(size),
        power,
        warmth,
        way: way.map(point),
      })),
      paints: painter.paints,
      hidden: [...visibility.hidden].map((id) => guids[id]),
      reshaped: [...shaper.all].map(([guid, { move, turn, size }]) => ({
        guid,
        move: point(move),
        turn,
        size: point(size),
      })),
      views: path.viewpoints.map(({ position, target, hour, seconds }) => ({
        position: point(position),
        target: point(target),
        hour,
        seconds,
      })),
      weather: { kind: weather.kind, strength: weather.strength, ground: weather.ground },
    };
  }

  private async restore(saved: Saved) {
    const { objects = [], paints = [], hidden = [], reshaped = [], views = [], weather } = saved;
    const { parts } = this;
    for (const { guid, move, turn, size } of reshaped)
      parts.shaper.set(guid, { move: vector(move), turn, size: vector(size) });
    const missing = new Set<string>();
    for (const kind of new Set(objects.map((o) => o.kind)))
      await parts.objects.prepare(kind).catch((e) => {
        missing.add(kind); // a file of the user that was moved: the rest still opens
        this.onError(e);
      });
    parts.objects.set(
      objects
        .filter((o) => !missing.has(o.kind))
        .map(({ kind, position, turn, size = [1, 1, 1], power, warmth, way = [] }) =>
          placed(kind, {
            position: vector(position),
            turn,
            size: vector(size),
            power: power ?? 1,
            warmth: warmth ?? 3000,
            way: way.map(vector),
          }),
        ),
    );
    parts.painter.set(parts.painter.known(paints));
    const ids = new Map(parts.guids.map((guid, id) => [guid, id]));
    const gone = hidden.flatMap((guid) => ids.get(guid) ?? []);
    if (gone.length) parts.visibility.show(gone, false);
    parts.weather.set((weather?.kind ?? "clear") as Kind, weather?.strength ?? 0.6);
    parts.weather.ground = (weather?.ground ?? "grass") as Ground;
    parts.path.restore(
      views.map(({ position, target, hour, seconds = 4 }) => ({
        position: vector(position),
        target: vector(target),
        hour,
        seconds,
      })),
    );
  }
}
