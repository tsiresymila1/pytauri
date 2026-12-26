// A film that walks through the building: which rooms, which doors open, and the camera.
import * as THREE from "three/webgpu";
import type { App } from "../app";
import * as api from "../client/apiClient";
import { boxOf } from "../scene/bounds";
import { setLens } from "../scene/look";
import { isLamp } from "../scene/shapes";
import { exportVideo } from "../scene/videoExport";
import { floorsOf, type Sight, type Stop, Visit } from "../scene/visit";
import { byId, status } from "../ui/dom";
import { toPage, type Triple } from "./units";

type Wanted = {
  path?: string;
  rooms?: string[];
  start?: Triple;
  around?: number;
  speed?: number;
  lens?: number;
  fps?: number;
  width?: number;
  height?: number;
  quick?: boolean;
};

const WAIST = 1; // metres: what is lower than this under a table is not a way
const WIDE = 3; // metres: a tree is walked under
const CHEST = 1.3; // metres
const SIGHT = 9; // metres: further is not better
const GLANCE = 3; // seconds of the visit between two places that are made ready

export const visiting = (app: App) => ({
  /** Without a path: plays it in the window. */
  film_visit: async ({
    path,
    lens = 20,
    fps = 60,
    width = 1920,
    height = 1080,
    quick,
    ...how
  }: Wanted) => {
    const { viewer } = app;
    const doors = (app.building?.elements ?? []).filter((e) => e.kind === "Door").map((e) => e.id);
    const visit = plan(app, new Set(doors), how);
    if (!visit.seen.length) throw new Error("no way was found into these rooms; give a `start`");
    const said = {
      seconds: Math.round(visit.seconds),
      metres: Math.round(visit.metres),
      rooms: visit.seen.map((s) => ({ ...s, from: Math.round(s.from) })),
      not_reached: visit.missed.map(({ name, storey }) => ({ name, storey })),
    };
    const seek = (time: number) => {
      const { x, y, z, yaw, pitch } = visit.at(time);
      viewer.camera.position.set(x, y, z);
      viewer.camera.rotation.set(pitch, yaw, 0, "YXZ");
      viewer.redraw();
    };
    const open = crossed(app, doors, visit).filter((id) => !app.visibility.hidden.has(id));
    viewer.drive(null);
    if (!path) {
      play(app, visit, seek, stage(app, open, lens));
      return { ...said, now: "it plays in the window; a click stops it" };
    }

    const position = viewer.camera.position.clone();
    const target = viewer.controls.target.clone();
    const leave = stage(app, open, lens);
    const begun = performance.now();
    try {
      const flight = { seconds: visit.seconds, seek, blurred: true };
      await exportVideo(viewer, flight, { fps, size: { width, height }, quick }, (done, total) => {
        const left = ((performance.now() - begun) / done) * (total - done);
        const part = Math.round((100 * done) / total);
        status(
          `Making the film: ${part} %, ${minutes(left)} left. It is slow here, not in the film.`,
        );
      });
    } finally {
      status("");
      leave();
      viewer.framing.go(position, target, false);
    }
    return { ...said, saved: await api.filmKeep({ path }) };
  },
});

/** Open the doors, and look as in a room. Returns how to put all back. */
function stage({ viewer, section }: App, doors: number[], lens: number) {
  const cuts = section.values;
  section.uncut();
  setLens(viewer.camera, lens);
  viewer.states.show(doors, false);
  viewer.redrawAll();
  return () => {
    viewer.states.show(doors, true);
    section.values = cuts;
    setLens(viewer.camera, Number(byId<HTMLInputElement>("lens").value));
    viewer.redrawAll();
  };
}

/** At once, at its real speed. */
function play({ viewer }: App, visit: Visit, seek: (time: number) => void, leave: () => void) {
  const listening = new AbortController();
  let time = 0;
  viewer.controls.enabled = false;
  const places = Array.from({ length: Math.ceil(visit.seconds / GLANCE) }, (_, i) => i * GLANCE);
  viewer.hold(
    true,
    places.map((at) => () => seek(at)),
  );
  const stop = () => viewer.drive(null);
  viewer.canvas.addEventListener("pointerdown", stop, { signal: listening.signal });
  viewer.drive({
    step: (seconds) => {
      time += seconds;
      seek(time);
      if (time >= visit.seconds) stop();
    },
    stop: () => {
      listening.abort();
      viewer.hold(false);
      const { camera, controls } = viewer;
      controls.target.copy(camera.position).add(camera.getWorldDirection(new THREE.Vector3()));
      controls.enabled = true;
      leave();
    },
  });
}

const minutes = (ms: number) =>
  ms > 90_000 ? `${Math.round(ms / 60_000)} min` : `${Math.ceil(ms / 1000)} s`;

function plan(app: App, doors: Set<number>, { rooms, start, around = 11.5, speed = 1 }: Wanted) {
  const { building, viewer } = app;
  if (!building?.rooms.length) throw new Error("no rooms are known here; use `save_film`");
  const level = (name: string) => building.storeys.findIndex((s) => s.name === name);
  const like = (text: string) =>
    !rooms || rooms.some((wanted) => text.toLowerCase().includes(wanted.toLowerCase()));
  const stops = building.rooms
    .flatMap(({ at, name, storey, area, outside }): Stop[] =>
      at && like(`${storey} ${name}`)
        ? [{ name, storey, area, outside: Boolean(outside), at: toPage(at as Triple) }]
        : [],
    )
    .sort((a, b) => level(a.storey) - level(b.storey));
  if (!stops.length) throw new Error("no such room; `describe` lists them");
  const each = (use: (corners: ArrayLike<number>) => void) => {
    const corners = new Float32Array(9);
    const give = (a: THREE.Vector3, b: THREE.Vector3, c: THREE.Vector3) => {
      [a, b, c].forEach((p, i) => p.toArray(corners, i * 3));
      use(corners);
    };
    viewer.triangles.each(give, doors);
    furniture(app).forEach(({ min, max }) => {
      const y = Math.min(max.y, min.y + WAIST);
      const at = (x: number, z: number) => new THREE.Vector3(x, y, z);
      give(at(min.x, min.z), at(max.x, min.z), at(max.x, max.z));
      give(at(min.x, min.z), at(max.x, max.z), at(min.x, max.z));
    });
  };
  // a car in the middle of a garage is not a wall
  const inRooms = new Set(
    building.elements.filter((e) => !["Wall", "CurtainWall"].includes(e.kind)).map((e) => e.id),
  );
  const clear = (a: Stop["at"], b: Stop["at"]) => {
    const from = new THREE.Vector3(a.x, b.y + CHEST, a.z);
    const way = new THREE.Vector3(b.x, b.y + CHEST, b.z).sub(from);
    const far = way.length();
    return far < 0.01 || !viewer.triangles.hit(from, way.normalize(), far, inRooms);
  };
  return new Visit(floorsOf(each, viewer.box, viewer.ground), stops, clear, sights(app), {
    start: start && toPage(start),
    around,
    speed,
  });
}

/** What a visitor looks at: far rather than at a wall that is near, windows, furniture. */
function sights(app: App) {
  const { triangles } = app.viewer;
  const kinds = app.building!.elements.map((e) => e.kind);
  const put = furniture(app).map((box) => box.getCenter(new THREE.Vector3()));
  return ({ x, y, z }: Stop["at"], yaw: number): Sight => {
    const eye = new THREE.Vector3(x, y, z);
    const look = (down: number) =>
      triangles.hit(
        eye,
        new THREE.Vector3(-Math.sin(yaw), down, -Math.cos(yaw)).normalize(),
        SIGHT,
      );
    const [ahead, lower] = [look(0), look(-0.35)];
    const far = ahead?.distance ?? SIGHT;
    const isKind = (kind: string, hit = ahead) =>
      hit?.element != null && kinds[hit.element] === kind;
    const low =
      isKind("FurnishingElement", lower) ||
      put.some((p) => {
        const off = Math.atan2(x - p.x, z - p.z) - yaw;
        const away = Math.hypot(x - p.x, z - p.z);
        return Math.cos(off) > 0.97 && away < far && Math.abs(p.y - y) < 2;
      });
    return { worth: far / SIGHT + (isKind("Window") ? 0.5 : 0) + (low ? 0.7 : 0), far, low };
  };
}

/** What was put in the rooms, and does not go away. */
function furniture({ objects }: App) {
  return objects.all
    .filter((o) => !isLamp(o.kind) && !o.way.length)
    .map((o) => objects.boxOf(o))
    .filter(({ min, max }) => Math.max(max.x - min.x, max.z - min.z) < WIDE);
}

/** The doors that the camera goes through: they are open in the film. */
function crossed({ viewer }: App, doors: number[], visit: Visit) {
  const point = new THREE.Vector3();
  const boxes = doors.map((id) => ({
    id,
    box: boxOf(viewer.model, new Set([id])).expandByScalar(0.15),
  }));
  const found = new Set<number>();
  for (const { x, y, z } of visit.places) {
    point.set(x, y - 0.6, z); // under the top of a door
    for (const { id, box } of boxes) if (box.containsPoint(point)) found.add(id);
  }
  return [...found];
}
