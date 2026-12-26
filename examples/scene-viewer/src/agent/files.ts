// The files an agent opens and saves.
import type { App } from "../app";
import * as api from "../client/apiClient";
import { exportVideo } from "../scene/videoExport";
import { status } from "../ui/dom";
import { toPage, type Triple } from "./units";

type View = { from: Triple; to: Triple; hour?: number; seconds?: number };
type Film = {
  path: string;
  views: View[];
  fps?: number;
  width?: number;
  height?: number;
  quick?: boolean;
};

type Render = { path?: string; width?: number; height?: number; samples?: number };

export type Openers = {
  file(path: string): Promise<void>;
  archicad(): Promise<void>;
  house(): Promise<void>;
  city(): Promise<void>;
};

export const files = (app: App, open: Openers) => ({
  source: () => app.source,

  open_file: async ({ path }: { path: string }) => {
    await open.file(path);
    return `${app.building?.elements.length ?? 0} elements`;
  },

  open_other: async ({ what }: { what: "archicad" | "house" | "city" }) => {
    await open[what]();
    return `${app.building?.name ?? what}: ${app.building?.elements.length ?? 0} elements`;
  },

  save_photo: ({ path, width, height }: { path: string; width?: number; height?: number }) =>
    app.photo.take(path, width && height ? { width, height } : undefined),

  /** By Blender. Returns the picture too: the agent looks at it. */
  render: async ({ path, width = 1920, height = 1080, samples }: Render) => {
    const picture = await app.realistic.make({ width, height }, samples);
    const [, jpeg] = picture.split(",");
    if (path) {
      const bytes = Uint8Array.from(atob(jpeg), (c) => c.charCodeAt(0));
      await api.photoSave(bytes.buffer, { headers: { "x-path": encodeURIComponent(path) } });
    }
    status("");
    return { jpeg };
  },

  save_board: ({ path }: { path: string }) => app.board.make(path),

  save_project: ({ path }: { path: string }) => app.project.saveAs(path),

  /** A flight through these views, in order. */
  save_film: async ({ path, views, fps = 30, width = 1920, height = 1080, quick }: Film) => {
    if (views.length < 2) throw new Error("a film needs two views or more");
    const { path: flight } = app.film;
    const hour = app.sun.hour;
    flight.restore(
      views.map((view) => ({
        position: toPage(view.from),
        target: toPage(view.to),
        hour: view.hour ?? hour,
        seconds: view.seconds ?? 4,
      })),
    );
    app.film.refresh();
    await exportVideo(app.viewer, flight, { fps, size: { width, height }, quick }, () => {});
    return api.filmKeep({ path });
  },
});
