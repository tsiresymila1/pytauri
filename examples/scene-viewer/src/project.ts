// Keeps what was added to each building, without asking.
import * as THREE from "three/webgpu";
import * as api from "./client/apiClient";
import type { CameraPath } from "./scene/cameraPath";
import type { Objects } from "./scene/objects";
import type { Painter } from "./scene/painter";

type Saved = Awaited<ReturnType<typeof api.projectLoad>>;
type Point = [number, number, number];

const CALM = 600; // milliseconds without a change before writing
const point = (v: THREE.Vector3) => v.toArray() as Point;
const vector = (p: unknown[]) => new THREE.Vector3(...(p as Point));

export class Project {
  private readonly objects: Objects;
  private readonly painter: Painter;
  private readonly path: CameraPath;
  private readonly onError: (e: unknown) => void;
  private source: string | null = null;
  private timer = 0;

  constructor(objects: Objects, painter: Painter, path: CameraPath, onError: (e: unknown) => void) {
    this.objects = objects;
    this.painter = painter;
    this.path = path;
    this.onError = onError;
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
    return {
      objects: this.objects.all.map(({ kind, position, turn, size }) => ({
        kind,
        position: point(position),
        turn,
        size,
      })),
      paints: this.painter.paints,
      views: this.path.viewpoints.map(({ position, target, hour }) => ({
        position: point(position),
        target: point(target),
        hour,
      })),
    };
  }

  private async restore({ objects = [], paints = [], views = [] }: Saved) {
    const kinds = new Set(objects.map((o) => o.kind));
    const missing = new Set<string>();
    for (const kind of kinds)
      await this.objects.prepare(kind).catch((e) => {
        missing.add(kind); // a file of the user that was moved: the rest still opens
        this.onError(e);
      });
    this.objects.set(
      objects
        .filter((o) => !missing.has(o.kind))
        .map(({ kind, position, turn, size = 1 }) => ({
          kind,
          position: vector(position),
          turn,
          size,
        })),
    );
    this.painter.set(new Map(paints.map((p) => [`${p.material}\n${p.guid}`, p.finish])));
    this.path.restore(
      views.map(({ position, target, hour }) => ({
        position: vector(position),
        target: vector(target),
        hour,
      })),
    );
  }
}
