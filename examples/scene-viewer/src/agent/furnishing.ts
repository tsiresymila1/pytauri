// What an agent does in and around the building. Each thing can be undone.
import * as THREE from "three/webgpu";
import type { App } from "../app";
import { finishOf } from "../scene/finishes";
import { nameOf } from "../scene/library";
import { type Placed, placed } from "../scene/placed";
import { isShape, withFinish } from "../scene/shapes";
import type { Ground } from "../scene/environment";
import { type Kind, KINDS } from "../scene/weather";
import { degrees, fromPage, radians, sizeFromPage, sizeToPage, toPage, type Triple } from "./units";

type Given = {
  kind: string;
  at: Triple;
  turn?: number;
  size?: Triple | number;
  finish?: string;
  way?: Triple[];
  power?: number;
  warmth?: number;
};
type Change = {
  guids: string[];
  move?: Triple;
  turn?: number;
  size?: Triple;
  hidden?: boolean;
};

export const furnishing = (app: App) => {
  const { editing, objects, viewer } = app;
  const said = (item: Placed, id: number) => ({
    id,
    kind: item.kind,
    name: nameOf(item.kind),
    at: fromPage(item.position),
    turn: degrees(item.turn),
    size: sizeFromPage(item.size),
  });
  const finish = (id: string) => {
    const known = finishOf(id);
    if (!known) throw new Error(`no such finish: ${id}; ask the library`);
    return known;
  };
  /** On what is under it, when no height is given. */
  const stand = ([x, y, z]: [number, number, number?]) => {
    if (z !== undefined && z !== null) return toPage([x, y, z]);
    const from = new THREE.Vector3(x, viewer.box.max.y + 10, -y);
    const hit = viewer.triangles.hit(from, new THREE.Vector3(0, -1, 0));
    return from.setY(hit ? from.y - hit.distance : viewer.ground);
  };

  return {
    objects: () => objects.all.map(said),

    add_objects: async ({ objects: wanted }: { objects: Given[] }) => {
      const made = wanted.map(({ kind, at, turn = 0, size = 1, way = [], ...rest }) => {
        const own = rest.finish && isShape(kind) ? withFinish(kind, finish(rest.finish).id) : kind;
        if (nameOf(own) === own) throw new Error(`no such object: ${kind}; ask the library`);
        return placed(own, {
          position: stand(at),
          turn: radians(turn),
          size: typeof size === "number" ? new THREE.Vector3(size, size, size) : sizeToPage(size),
          power: rest.power ?? 1,
          warmth: rest.warmth ?? 3000,
          way: way.map(stand),
        });
      });
      await editing.addAll(made);
      const first = objects.all.length - made.length;
      return made.map((item, i) => said(item, first + i));
    },

    remove_objects: ({ ids }: { ids?: number[] }) => {
      const all = objects.all;
      const gone = ids ? ids.map((id) => all[id]).filter(Boolean) : [...all];
      editing.choose(null);
      editing.removeAll(gone);
      return `${gone.length} removed; the others have new ids`;
    },

    change_elements: ({ guids, move, turn, size, hidden }: Change) => {
      const chosen = (app.building?.elements ?? []).filter((e) => guids.includes(e.guid));
      if (!chosen.length) throw new Error("no such element; ask for the elements");
      if (hidden !== undefined) {
        const ids = chosen.map((e) => e.id);
        if (hidden) editing.hide(ids);
        else app.visibility.show(ids, true);
      }
      for (const element of move || turn !== undefined || size ? chosen : []) {
        editing.chooseElements([element]);
        const pose = editing.pose!;
        if (move) pose.position.add(toPage(move));
        if (turn) pose.turn += radians(turn);
        if (size) pose.size.copy(sizeToPage(size).divide(editing.original));
        editing.drag(pose);
        editing.drop();
      }
      app.deselect();
      return `${chosen.length} changed`;
    },

    /** On elements, or on everything that has a material in the file. */
    paint: ({
      guids,
      material,
      finish: id,
    }: {
      guids?: string[];
      material?: string;
      finish: string;
    }) => {
      const { painter, painting } = app;
      const same = (name: string) =>
        !material || name.toLowerCase().includes(material.toLowerCase());
      const partsOf = (names: string[]) => names.flatMap((name) => painter.everywhere(name));
      let parts = partsOf(painter.materials.filter(same));
      if (!parts.length) {
        // the name of what it is built with, not of its surface
        const built = app.building!.elements.filter((e) => same(e.material)).map((e) => e.guid);
        parts = partsOf(painter.materials).filter(
          (part) => built.includes(part.guid) && !part.material.startsWith("glass"),
        );
      }
      parts = parts
        .filter((part) => !guids || guids.includes(part.guid))
        // a window keeps its glass, unless it is asked for
        .filter((part) => material || id === "original" || !part.material.startsWith("glass"));
      if (!parts.length)
        throw new Error(`nothing has it; there is ${painter.materials.join(", ")}`);
      painting.paint(parts, id === "original" ? null : finish(id));
      return `${parts.length} parts painted`;
    },

    sky: ({
      hour,
      day,
      weather,
      strength,
      ground,
    }: {
      hour?: number;
      day?: string;
      weather?: Kind;
      ground?: Ground;
      strength?: number;
    }) => {
      if (weather && !KINDS.includes(weather)) throw new Error(`weather: ${KINDS.join(", ")}`);
      if (weather || strength !== undefined) {
        app.weather.set(weather ?? app.weather.kind, strength ?? app.weather.strength);
        app.project.touch();
      }
      if (ground) {
        app.weather.ground = ground;
        app.project.touch();
      }
      if (hour !== undefined) app.sun.hour = Math.min(24, Math.max(0, hour));
      return day ? app.sun.setDay(day).then(() => "done") : "done";
    },

    street: async () => {
      await app.surround();
      return "a street in front, neighbours, trees, passers-by";
    },
    light_rooms: async () => {
      const before = objects.all.length;
      await app.lightRooms();
      return `${objects.all.length - before} lamps`;
    },
    undo: () => {
      editing.history.undo();
      return "undone";
    },
  };
};
