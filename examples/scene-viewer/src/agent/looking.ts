// What an agent sees: the building in words, and in pictures.
import * as THREE from "three/webgpu";
import type { App } from "../app";
import type { Element } from "../building";
import { capture, inSize } from "../scene/capture";
import { FINISHES } from "../scene/finishes";
import { GROUPS } from "../scene/library";
import { setLens } from "../scene/look";
import type { Axis } from "../scene/section";
import { KINDS } from "../scene/weather";
import { byId } from "../ui/dom";
import { fromPage, sizeFromPage, toPage, type Triple } from "./units";

const SIDES: Record<string, Triple> = {
  south: [0, -1, 0.28],
  north: [0, 1, 0.28],
  east: [1, 0, 0.28],
  west: [-1, 0, 0.28],
  southeast: [0.7, -0.9, 0.45],
  southwest: [-0.7, -0.9, 0.45],
  northeast: [0.7, 0.9, 0.45],
  northwest: [-0.7, 0.9, 0.45],
  above: [0, -0.001, 1],
};
const PICTURES = 24; // averaged

type Look = {
  view?: string;
  storey?: string;
  from?: Triple;
  to?: Triple;
  lens?: number;
  keep_cut?: boolean;
};
type Filter = { kind?: string; storey?: string; name?: string };

let kept: {
  position: THREE.Vector3;
  target: THREE.Vector3;
  lens: string;
  cuts: Record<Axis, number>;
} | null = null;

export const looking = (app: App) => ({
  describe: () => {
    const { building, viewer, objects } = app;
    const { min, max } = viewer.box;
    const kinds: Record<string, number> = {};
    for (const { kind } of building?.elements ?? []) kinds[kind] = (kinds[kind] ?? 0) + 1;
    const { weather } = viewer.environment;
    return {
      name: building?.name ?? null,
      storeys: building?.storeys ?? [],
      elements: kinds,
      rooms: building?.rooms ?? [],
      // the corners, seen from the south-west and from the north-east
      box: [
        fromPage(new THREE.Vector3(min.x, min.y, max.z)),
        fromPage(new THREE.Vector3(max.x, max.y, min.z)),
      ],
      ground: viewer.ground,
      to_check: building?.issues?.length ?? 0,
      objects: objects.all.length,
      hidden: app.visibility.hidden.size,
      painted: painted(app),
      sky: {
        hour: app.sun.hour,
        weather: weather.kind,
        strength: weather.strength,
        ground: app.weather.ground,
      },
    };
  },

  /** What to check in the building; with a number, the view goes there. */
  check: ({ number }: { number?: number }) => {
    const issues = (app.building?.issues ?? []).map((issue, i) => ({ number: i, ...issue }));
    if (number === undefined) return issues;
    if (!issues[number]) throw new Error(`no such number; there are ${issues.length} to check`);
    app.lookInto(issues[number], false);
    return issues[number];
  },

  elements: ({ kind, storey, name }: Filter) => {
    const like = (text: string, wanted?: string) =>
      !wanted || text.toLowerCase().includes(wanted.toLowerCase());
    const chosen = (app.building?.elements ?? []).filter(
      (e) => like(e.kind, kind) && like(e.storey, storey) && like(e.name, name),
    );
    const surfaces = new Map<string, string[]>();
    for (const material of app.painter.materials)
      for (const { guid } of app.painter.everywhere(material))
        surfaces.set(guid, [...(surfaces.get(guid) ?? []), material.split("|")[1]]);
    if (!kind && !storey && !name && chosen.length > 60) {
      const groups = new Map<string, number>();
      for (const e of chosen) {
        const key = JSON.stringify([e.kind, e.storey, surfaces.get(e.guid) ?? []]);
        groups.set(key, (groups.get(key) ?? 0) + 1);
      }
      const rows = [...groups].map(([key, count]) => {
        const [of, on, what] = JSON.parse(key);
        return { kind: of, storey: on, surfaces: what, count };
      });
      return [{ note: "a summary: filter to have the elements one by one" }, ...rows];
    }
    return chosen
      .slice(0, 400)
      .map((e) => ({ ...plain(e), surfaces: surfaces.get(e.guid) ?? [], ...where(app, e.guid) }));
  },

  library: () => ({
    objects: Object.fromEntries(GROUPS.map(({ name, kinds }) => [name, kinds])),
    finishes: Object.fromEntries(FINISHES.map(({ id, name }) => [id, name])),
    paint: "paint#rrggbb is a paint of any colour",
    weather: KINDS,
    views: [...Object.keys(SIDES), "whole", "plan"],
  }),

  look: ({ view, storey, from, to, lens, keep_cut }: Look) => {
    const { viewer, section } = app;
    const { framing, camera } = viewer;
    if (!keep_cut) section.uncut();
    if (lens) {
      const input = byId<HTMLInputElement>("lens");
      input.value = String(lens);
      input.dispatchEvent(new Event("input"));
      setLens(camera, lens); // the slider has less room than an agent asks
    }
    const center = viewer.box.getCenter(new THREE.Vector3());
    if (from) framing.go(toPage(from), to ? toPage(to) : center, false);
    else if (view === "plan" || storey) {
      const levels = app.building?.storeys ?? [];
      const level = levels.find((s) => s.name === storey) ?? levels[0];
      if (!level) throw new Error("this model has no storeys");
      section.plan(level.elevation, false);
      framing.lookFromAbove(false);
    } else if (view && view !== "whole") {
      const side = SIDES[view];
      if (!side) throw new Error(`no such view; there are ${Object.keys(SIDES).join(", ")}`);
      const far = viewer.box.getSize(new THREE.Vector3()).length() * 1.35;
      framing.go(toPage(side).normalize().multiplyScalar(far).add(center), center, false);
    } else framing.lookAtModel(false);
    return "looking";
  },

  /** Where the view was before an agent looked around. */
  view_keep: () => {
    const { camera, controls } = app.viewer;
    kept = {
      position: camera.position.clone(),
      target: controls.target.clone(),
      lens: byId<HTMLInputElement>("lens").value,
      cuts: app.section.values,
    };
    return "kept";
  },
  view_back: () => {
    if (!kept) return "nothing to go back to";
    app.section.values = kept.cuts;
    setLens(app.viewer.camera, Number(kept.lens));
    byId<HTMLInputElement>("lens").value = kept.lens;
    app.viewer.framing.go(kept.position, kept.target, false);
    kept = null;
    return "back";
  },

  /** A picture of what the camera sees now. */
  picture: async ({ width = 1280, height = 800 }: { width?: number; height?: number }) => {
    const { viewer } = app;
    const size = { width: Math.min(3840, width), height: Math.min(2160, height) };
    const copy = Object.assign(document.createElement("canvas"), size);
    const bytes = await inSize(viewer, size, () => capture(viewer, copy, "image/jpeg", PICTURES));
    return { jpeg: base64(new Uint8Array(bytes)) };
  },
});

/** What covers the colours of the file: an agent must not take it for them. */
function painted(app: App) {
  const over: Record<string, Record<string, number>> = {};
  for (const { material, finish } of app.painter.paints) {
    const surface = (over[material.split("|")[1]] ??= {});
    surface[finish] = (surface[finish] ?? 0) + 1;
  }
  const none = "nothing: the colours are those of the file";
  return Object.keys(over).length
    ? {
        surfaces: over,
        note: 'painted here, over the colours of the file: "original" brings them back',
      }
    : none;
}

const plain = ({ guid, name, kind, storey, material, area, volume }: Element) => ({
  guid,
  name,
  kind,
  storey,
  material,
  area: Math.round(area * 100) / 100,
  volume: volume == null ? null : Math.round(volume * 1000) / 1000,
});

function where(app: App, guid: string) {
  const box = app.shaper.boxOf(guid);
  const { move, size } = app.shaper.changeOf(guid);
  const foot = box.getCenter(new THREE.Vector3()).setY(box.min.y).add(move);
  return {
    at: fromPage(foot),
    size: sizeFromPage(box.getSize(new THREE.Vector3()).multiply(size)),
  };
}

function base64(bytes: Uint8Array) {
  let text = "";
  for (let i = 0; i < bytes.length; i += 0x8000)
    text += String.fromCharCode(...bytes.subarray(i, i + 0x8000));
  return btoa(text);
}
