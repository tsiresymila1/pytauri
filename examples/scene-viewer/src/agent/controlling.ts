// The rest of what the user can do with the mouse: cuts, what is shown and selected, the look,
// a visit, the window. An agent uses the same buttons, so that the panels say the truth.
import * as THREE from "three/webgpu";
import type { App } from "../app";
import * as api from "../client/apiClient";
import { boxOf } from "../scene/bounds";
import { nameOf } from "../scene/library";
import { finishOf } from "../scene/finishes";
import { isShape, withFinish } from "../scene/shapes";
import { byId } from "../ui/dom";
import { degrees, fromPage, radians, sizeToPage, toPage, type Triple } from "./units";

type Cut = { below?: number; west_of?: number; north_of?: number; storey?: string };
type Shown = { do: "hide" | "show" | "only" | "all" } & Chosen;
type Chosen = { guids?: string[]; kind?: string; storey?: string };
type Style = { lens?: number; exposure?: number; white_model?: boolean; movement?: boolean };
type ObjectChange = {
  id: number;
  at?: Triple;
  turn?: number;
  size?: Triple | number;
  finish?: string;
  power?: number;
  warmth?: number;
  way?: Triple[];
};

/** As if the user had moved it, or clicked on it. */
const use = (id: string, value: number | boolean) => {
  const input = byId<HTMLInputElement>(id);
  if (typeof value === "boolean") input.checked = value;
  else input.value = String(value);
  input.dispatchEvent(new Event(typeof value === "boolean" ? "change" : "input"));
};

export const controlling = (app: App) => {
  const { editing, objects, viewer, visibility, selection } = app;
  const find = ({ guids, kind, storey }: Chosen) => {
    if (!guids && !kind && !storey) throw new Error("say which: guids, kind or storey");
    const like = (text: string, wanted?: string) =>
      !wanted || text.toLowerCase().includes(wanted.toLowerCase());
    const found = (app.building?.elements ?? []).filter(
      (e) => (!guids || guids.includes(e.guid)) && like(e.kind, kind) && like(e.storey, storey),
    );
    if (!found.length) throw new Error("no such element; ask for the elements");
    return found;
  };
  const objectAt = (id: number) => {
    const object = objects.all[id];
    if (!object) throw new Error(`no object ${id}; ask for the objects`);
    return object;
  };
  const checked = (id: string) => byId<HTMLInputElement>(id).checked;

  return {
    /** What is on the screen now, besides the building itself. */
    state: () => {
      const { camera, controls } = viewer;
      const object = editing.object;
      return {
        camera: {
          from: fromPage(camera.position),
          to: fromPage(controls.target),
          lens: Number(byId<HTMLInputElement>("lens").value),
        },
        style: {
          exposure: Number(byId<HTMLInputElement>("exposure").value),
          white_model: checked("white"),
          movement: checked("life"),
        },
        selected: selection.ids.map((id) => app.building!.elements[id].guid),
        selected_object: object ? objects.all.indexOf(object) : null,
        materials: app.painter.materials,
        walking: app.walk.on,
        full_screen: app.presentation.on,
        recording: app.record.on,
        panel: app.tabs.current,
        can_undo: editing.history.canUndo,
        can_redo: editing.history.canRedo,
      };
    },

    cut: ({ below, west_of, north_of, storey }: Cut) => {
      if (storey) {
        const level = app.building?.storeys.find((s) => s.name === storey);
        if (!level) throw new Error("no such storey; ask describe");
        below = level.elevation + 1.2;
      }
      const none = (axis: Parameters<typeof app.section.most>[0]) => app.section.most(axis);
      app.section.set("height", below ?? none("height"));
      app.section.set("eastWest", west_of ?? none("eastWest"));
      app.section.set("northSouth", north_of === undefined ? none("northSouth") : -north_of);
      viewer.redrawAll();
      return "cut";
    },

    show: ({ do: what, ...chosen }: Shown) => {
      if (what === "all") visibility.all();
      else {
        const ids = find(chosen).map((e) => e.id);
        if (what === "only") visibility.only(ids);
        else if (what === "hide") editing.hide(ids);
        else visibility.show(ids, true);
      }
      return `${visibility.hidden.size} elements are hidden`;
    },

    select: ({ object, ...chosen }: Chosen & { object?: number }) => {
      app.deselect();
      if (object !== undefined) {
        editing.choose(objectAt(object));
        return nameOf(objectAt(object).kind);
      }
      if (!chosen.guids && !chosen.kind && !chosen.storey) return "nothing is selected";
      const found = find(chosen);
      selection.set(found.map((e) => e.id));
      return `${found.length} selected`;
    },

    /** Closer to elements, or to an object. */
    focus: ({ object, ...chosen }: Chosen & { object?: number }) => {
      const box =
        object === undefined
          ? boxOf(viewer.model, new Set(find(chosen).map((e) => e.id)))
          : objects.boxOf(objectAt(object));
      const { target } = viewer.controls;
      const away = viewer.camera.position.clone().sub(target).normalize();
      const size = Math.max(1, box.getSize(new THREE.Vector3()).length());
      const center = box.getCenter(new THREE.Vector3());
      viewer.framing.go(center.clone().addScaledVector(away, size * 1.6), center, false);
      return { from: fromPage(viewer.camera.position), to: fromPage(center) };
    },

    style: ({ lens, exposure, white_model, movement }: Style) => {
      if (lens !== undefined) use("lens", lens);
      if (exposure !== undefined) use("exposure", exposure);
      if (white_model !== undefined) use("white", white_model);
      if (movement !== undefined) use("life", movement);
      return "done";
    },

    change_object: ({ id, at, turn, size, finish, power, warmth, way }: ObjectChange) => {
      let object = objectAt(id);
      if (finish) {
        const known = finishOf(finish);
        if (!known) throw new Error(`no such finish: ${finish}; ask the library`);
        if (!isShape(object.kind)) throw new Error("only shapes take a finish");
        object = { ...object, kind: withFinish(object.kind, known.id) };
        return editing.replace(objects.all[id], object).then(() => ({ id }));
      }
      editing.choose(object);
      if (at || turn !== undefined || size !== undefined) {
        const pose = editing.pose!;
        if (at) pose.position.copy(toPage(at));
        if (turn !== undefined) pose.turn = radians(turn);
        if (typeof size === "number") pose.size.setScalar(size);
        else if (size) pose.size.copy(sizeToPage(size));
        editing.drag(pose);
        editing.drop();
      }
      if (power !== undefined || warmth !== undefined)
        editing.adjust({ power: power ?? object.power, warmth: warmth ?? object.warmth });
      if (way) editing.send(object, way.map(toPage));
      app.deselect();
      return { id, at: fromPage(object.position), turn: degrees(object.turn) };
    },

    /** A copy of an element or of an object, that can be put anywhere. */
    copy: async ({ guid, object }: { guid?: string; object?: number }) => {
      if (object !== undefined) editing.choose(objectAt(object));
      else editing.chooseElements(find({ guids: [guid ?? ""] }));
      await editing.duplicate();
      const made = editing.object!;
      app.deselect();
      return { id: objects.all.indexOf(made), at: fromPage(made.position) };
    },

    restore: (chosen: Chosen) => {
      editing.chooseElements(find(chosen));
      editing.restore();
      app.deselect();
      return "as in the file";
    },

    measure: ({ from, to, clear }: { from?: Triple; to?: Triple; clear?: boolean }) => {
      if (clear) app.measures.clear();
      if (!from || !to) return "done";
      app.measures.add(toPage(from));
      const distance = app.measures.add(toPage(to))!;
      viewer.redraw();
      return `${distance.toFixed(3)} m`;
    },

    schedule: async ({ path }: { path?: string }) => {
      const { building } = app;
      if (!building) throw new Error("only buildings have a schedule");
      if (path) return api.scheduleExport({ building, path });
      return { elements: await api.scheduleCompute(building.elements), rooms: building.rooms };
    },

    redo: () => {
      editing.history.redo();
      return "done again";
    },

    walk: ({ on, to }: { on?: boolean; to?: Triple }) => {
      if (on === false) {
        app.walk.set(false);
        return "not on foot any more";
      }
      if (!app.walk.on) app.walk.set(true);
      if (to) app.walk.goTo(toPage(to));
      return "on foot";
    },

    window: async ({ panel, full_screen }: { panel?: string; full_screen?: boolean }) => {
      if (full_screen !== undefined) await app.presentation.set(full_screen);
      if (panel === "none") app.tabs.close();
      else if (panel) {
        if (!document.querySelector(`#rail [aria-controls="${CSS.escape(panel)}"]`))
          throw new Error("no such panel");
        app.tabs.open(panel);
      }
      return "done";
    },

    /** The film of what happens in the view. */
    record: async ({ path }: { path?: string }) => {
      if (!app.record.on) {
        if (path) throw new Error("nothing is being recorded");
        await app.record.start();
        return "recording; ask again with a path to stop";
      }
      if (!path) throw new Error("already recording; give a path to stop");
      await app.record.stop();
      return api.filmKeep({ path });
    },
  };
};
