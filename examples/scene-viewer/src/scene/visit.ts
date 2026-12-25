// A visit of a building on foot: in by the entrance, from room to room through the doors, up
// the stairs, and a look around each room. It gives the camera at any time, for a film.
import { Floors, type EachTriangle, type Spot } from "./floors";

const EYES = 1.6; // metres
const RATE = 30; // times per second that the way is worked out
const AHEAD = 1.5; // metres: where one looks while walking
const OUTSIDE = 45; // squares walked before the entrance: 4.5 m
const MARGIN = 6; // metres around the building
const NEAR = 1.5; // metres from the middle of a room, when a table is there
const LOOK = 1.5; // metres walked before the middle of a room, and after, while looking around
const ROUND = 7; // points of 10 cm: a corner is cut over this
const TURNING = 0.7; // seconds to go back
const TURN = 0.8; // radians per second, at a corner
const PASSAGE = /stair|escalier|couloir|corridor|hallway/i; // seen while walking: nobody stops there
const SOFT = 0.35; // seconds: a head does not start, stop or turn at once
const ENTRANCE = /entr[ayé]|entrance|hall|foyer|lobby|vestibule|porch|v[ée]randah?/i;
const SIDES = 3; // squares kept from the walls when a corner is cut
const FULL = 2 * Math.PI;
const HEAD = 0.7; // radians per second: a head that turns, on average
const STARE = 0.7; // seconds on each thing
const USUAL = 8; // seconds for a room with one door, at this pace

export type Stop = { name: string; storey: string; area: number; outside: boolean; at: Spot };
export type Wishes = {
  /** Where to begin, in place of the entrance. */
  start?: Spot;
  /** Metres per second. */
  speed: number;
  /** Seconds to look around a room with one door. */
  around: number;
};
/** In a direction: is it worth a look, how far one sees, is it lower than the eyes. */
export type Sight = { worth: number; far: number; low: boolean };
/** `angle`: from the way one came in. `at`: the thing that is looked at. */
type Glance = { angle: number; yaw: number; pitch: number; at?: { x: number; z: number } };
type Seen = { name: string; storey: string; from: number };

export class Visit {
  /** Each one, and when the camera begins to look around. */
  readonly seen: Seen[] = [];
  /** No way was found to these ones. */
  readonly missed: Stop[] = [];
  metres = 0;
  /** x, y, z, yaw and pitch, `RATE` times per second. */
  private moves: number[][] = [];
  private readonly floors: Floors;
  private readonly wishes: Wishes;
  private readonly worth: (eye: Spot, yaw: number) => Sight;

  /** `stops`: storey after storey. `clear`: nothing is between these two points.
   * `worth`: what there is to see in a direction. */
  constructor(
    floors: Floors,
    stops: Stop[],
    clear: (a: Spot, b: Spot) => boolean,
    worth: (eye: Spot, yaw: number) => Sight,
    wishes: Wishes,
  ) {
    this.floors = floors;
    this.wishes = wishes;
    this.worth = worth;
    const { start } = wishes;
    const starts = start ? floors.near(start, NEAR).slice(0, 1) : floors.edge();
    const reach = floors.from(starts);
    const places = new Map<Stop, number>();
    for (const stop of stops.filter(({ name }) => !PASSAGE.test(name))) {
      const place = floors
        .near(stop.at, NEAR)
        .find((p) => reach.cost[p] < Infinity && clear(stop.at, floors.spot(p)));
      if (place === undefined) this.missed.push(stop);
      else places.set(stop, place);
    }
    if (!places.size) return;

    let here = starts[0];
    let first: Stop | undefined;
    if (!start) {
      // the entrance is the one that leads to the hall, or else to the largest room
      const { storey } = [...places.keys()][0];
      const worth = (s: Stop) =>
        Number(ENTRANCE.test(s.name)) * 1e6 - Number(s.outside) * 1e5 + s.area;
      const low = [...places.keys()].filter((s) => s.storey === storey);
      first = low.sort((a, b) => worth(b) - worth(a))[0];
      const way = floors.way(reach, places.get(first)!);
      const inside = way.findIndex((p) => !floors.isOpen(p));
      here = way[Math.max(0, inside - OUTSIDE)];
    }
    this.walkAll(here, places, first);
  }

  get seconds() {
    return Math.max(0, (this.moves.length - 1) / RATE);
  }

  /** Where the camera is after some seconds, and where it looks. */
  at(time: number) {
    const place = Math.min(this.moves.length - 1, Math.max(0, time * RATE));
    const [a, b] = [this.moves[Math.floor(place)], this.moves[Math.ceil(place)]];
    const [x, y, z, yaw, pitch] = a.map((v, i) => v + (b[i] - v) * (place % 1));
    return { x, y, z, yaw, pitch };
  }

  /** All the places of the camera, for those who look for the doors on the way. */
  get places(): Spot[] {
    return this.moves.map(([x, y, z]) => ({ x, y, z }));
  }

  /** `first`, then storey after storey, the nearest room first. */
  private walkAll(start: number, places: Map<Stop, number>, first?: Stop) {
    const way: Spot[] = [];
    const marks: { stop: Stop; point: number }[] = [];
    const left = new Map(places);
    for (let here = start; left.size;) {
      const reach = this.floors.from([here]);
      const { storey } = [...left.keys()][0];
      const [stop, place] = [...left]
        .filter(([s]) => (left.has(first!) ? s === first : s.storey === storey))
        .sort((a, b) => reach.cost[a[1]] - reach.cost[b[1]])[0];
      left.delete(stop);
      if (reach.cost[place] === Infinity) {
        this.missed.push(stop); // one can leave the start, but not come back to it
        continue;
      }
      way.push(...this.soften(this.floors.way(reach, place)));
      marks.push({ stop, point: way.length - 1 });
      here = place;
    }
    if (marks.length) this.film(way, marks);
  }

  /** The squares make corners: pull the way straight, as far as the walls allow. */
  private soften(places: number[]): Spot[] {
    const { floors } = this;
    const way = places.map((p) => floors.spot(p));
    const least = places.map((p) => Math.min(SIDES, floors.roomOf(p)));
    for (let turn = 0; turn < 150; turn++)
      for (let i = 1; i < way.length - 1; i++) {
        const [a, b] = [way[i - 1], way[i + 1]];
        const moved = { x: (a.x + b.x) / 2, y: way[i].y, z: (a.z + b.z) / 2 };
        const place = floors.under(moved);
        if (place >= 0 && floors.roomOf(place) >= least[i])
          way[i] = { ...moved, y: floors.spot(place).y };
      }
    // corners are rounded, and the eyes do not jump at each step of a stair; both ends stay
    const round = (values: number[], reach: number) => {
      const soft = calm(values, reach);
      return values.map((v, i) => {
        const part = Math.min(1, i / reach, (values.length - 1 - i) / reach);
        return v + (soft[i] - v) * part;
      });
    };
    const [xs, zs] = [way.map((p) => p.x), way.map((p) => p.z)].map((v) => round(v, ROUND));
    const ys = round(
      way.map((p) => p.y),
      ROUND,
    );
    return xs.map((x, i) => ({ x, y: ys[i], z: zs[i] }));
  }

  /** One movement from the entrance to the last room: slower where one looks around, but it
   * never stops. */
  private film(way: Spot[], marks: { stop: Stop; point: number }[]) {
    const { speed, around: seconds } = this.wishes;
    const lengths = lengthsOf(way);
    const total = (this.metres = lengths[lengths.length - 1]);
    const middles = marks.map(({ point }) => lengths[point]);
    const zones = middles.map((middle, i) => {
      const [before, after] = [middle - (middles[i - 1] ?? 0), (middles[i + 1] ?? total) - middle];
      const half = Math.min(LOOK, 0.48 * before, after ? 0.48 * after : LOOK);
      const [from, to] = [middle - half, Math.min(total, middle + half)];
      const [come, go] = [towards(way, from, lengths), towards(way, to, lengths)];
      const at = along(way, lengths, middle);
      const glances = this.glances({ ...at, y: at.y + EYES }, come ?? 0, go ?? come ?? 0);
      const long = glances.reduce((sum, { angle }, k) => sum + travel(angle, glances[k - 1]), 0);
      const calmly = long / HEAD + STARE * (glances.length - 2);
      return { from, to, glances, seconds: (seconds * calmly) / USUAL };
    });

    // how far one is, at each time
    const pace = (at: number) => {
      const zone = zones.find(({ from, to }) => at >= from && at < to);
      if (zone) return Math.min(speed, (zone.to - zone.from) / zone.seconds);
      const [now, soon] = [towards(way, at, lengths), towards(way, at + 0.3, lengths)];
      const bend = now === null || soon === null ? 0 : Math.abs(around(soon - now)) / 0.3;
      return Math.max(0.3, Math.min(speed, TURN / Math.max(bend, 0.01)));
    };
    const walked = [0];
    while (walked[walked.length - 1] < total - 1e-4) {
      const at = walked[walked.length - 1];
      walked.push(Math.min(total, at + pace(at) / RATE));
    }
    const done = calm(walked);

    // where one looks
    const yaws: number[] = [];
    for (const at of done) {
      const last = yaws[yaws.length - 1] ?? 0;
      const goal = towards(way, at, lengths) ?? last;
      yaws.push(last + around(goal - last));
    }
    let [turned, end] = [0, 0];
    const looks = [...yaws];
    const nods = done.map(() => 0);
    zones.forEach(({ from, to, glances }, i) => {
      const begin = Math.max(
        end,
        done.findIndex((d) => d >= from),
      );
      const found = done.findIndex((d) => d >= to - 1e-3);
      const stop = found < 0 ? done.length - 1 : found;
      for (let k = end; k < begin; k++) looks[k] = yaws[k] + turned;
      const first = yaws[begin] + turned;
      for (let k = begin; k <= stop; k++) {
        const part = (k - begin) / Math.max(1, stop - begin);
        const { yaw, pitch } = gaze(glances, part, along(way, lengths, done[k]));
        looks[k] = first + yaw;
        nods[k] = pitch;
      }
      turned = first + glances[glances.length - 1].angle - yaws[stop];
      end = stop + 1;
      const { name, storey } = marks[i].stop;
      this.seen.push({ name, storey, from: begin / RATE });
    });
    for (let k = end; k < looks.length; k++) looks[k] = yaws[k] + turned;
    const turns = calm(looks);

    // back from the end of a room: a curve in time, not a shock
    const straight = done.map((at) => along(way, lengths, at));
    const axis = (of: (p: Spot) => number) => calm(straight.map(of), TURNING * RATE);
    const [xs, ys, zs] = [axis((p) => p.x), axis((p) => p.y), axis((p) => p.z)];
    const spots = xs.map((x, i) => ({ x, y: ys[i], z: zs[i] }));
    const slopes = calm(
      done.map((at, i) => {
        const then = along(way, lengths, Math.min(total, at + AHEAD));
        return Math.atan2(then.y - spots[i].y, AHEAD) * 0.35 + nods[i]; // a little to where a stair goes
      }),
    );
    this.moves = spots.map(({ x, y, z }, i) => [x, y + EYES, z, turns[i], slopes[i]]);
  }

  /** What a visitor looks at in a room, from the way in to the way out: first to the side that
   * will be behind, then what is worth it on the way to the door. */
  private glances(eye: Spot, come: number, go: number): Glance[] {
    const out = around(go - come);
    const [side, size] = [out < 0 ? -1 : 1, Math.abs(out)];
    const usual =
      size > 2.1 ? [-0.8, 0.65, 1.85] : size > 0.8 ? [-0.9, size / 2 - 0.1, size + 0.6] : [-1, 1];
    const found = usual.map((about): Glance => {
      const sights = [-0.45, -0.3, -0.15, 0, 0.15, 0.3, 0.45].map((more) => {
        const angle = side * (about + more);
        return { angle, ...this.worth(eye, come + angle) };
      });
      const { angle, far, low } = sights.reduce((a, b) => (b.worth > a.worth + 0.02 ? b : a));
      const yaw = come + angle;
      const away = Math.max(4, far); // a wall that is near would turn the head too much
      const at = { x: eye.x - Math.sin(yaw) * away, z: eye.z - Math.cos(yaw) * away };
      return { angle, yaw, pitch: low ? -0.16 : -0.03, at };
    });
    return [{ angle: 0, yaw: come, pitch: 0 }, ...found, { angle: out, yaw: go, pitch: 0 }];
  }
}

/** The floors of a building, and of what is around it. */
export function floorsOf(each: EachTriangle, { min, max }: { min: Spot; max: Spot }, lawn: number) {
  const bounds = {
    min: { x: min.x - MARGIN, y: min.y, z: min.z - MARGIN },
    max: { x: max.x + MARGIN, y: max.y, z: max.z + MARGIN },
  };
  return new Floors(each, bounds, lawn);
}

/** Each value is the average of those just before and just after it: no jerk is left. */
function calm(values: number[], reach = 3 * SOFT * RATE): number[] {
  const far = Math.round(reach);
  const weights = Array.from({ length: 2 * far + 1 }, (_, k) =>
    Math.exp(-(((3 * (k - far)) / reach) ** 2) / 2),
  );
  const whole = weights.reduce((a, b) => a + b);
  return values.map((_, i) => {
    let sum = 0;
    for (let k = 0; k < weights.length; k++)
      sum += values[Math.min(values.length - 1, Math.max(0, i + k - far))] * weights[k];
    return sum / whole;
  });
}

/** Between a half turn to the left, and one to the right. */
const around = (angle: number) => angle - FULL * Math.round(angle / FULL);

const travel = (angle: number, before?: Glance) => (before ? Math.abs(angle - before.angle) : 0);

/** Where the eyes are at a part of the time. They stay on a thing while one walks by, then go
 * to the next one: quicker in the middle, as a head does. */
function gaze(glances: Glance[], part: number, { x, z }: Spot) {
  const seen = ({ angle, yaw, at }: Glance) =>
    at ? angle + around(Math.atan2(x - at.x, z - at.z) - yaw) : angle;
  const times = glances.slice(1).map((g, i) => ({
    move: travel(g.angle, glances[i]) / HEAD,
    stay: i < glances.length - 2 ? STARE : 0,
  }));
  let left = part * times.reduce((sum, { move, stay }) => sum + move + stay, 0);
  for (const [i, { move, stay }] of times.entries()) {
    const [a, b] = [glances[i], glances[i + 1]];
    if (left <= move + stay) {
      const t = Math.min(1, left / Math.max(move, 1e-6));
      const done = t * t * (3 - 2 * t);
      return {
        yaw: seen(a) + (seen(b) - seen(a)) * done,
        pitch: a.pitch + (b.pitch - a.pitch) * done,
      };
    }
    left -= move + stay;
  }
  const last = glances[glances.length - 1];
  return { yaw: last.angle, pitch: last.pitch };
}

function lengthsOf(way: Spot[]) {
  const lengths = [0];
  for (let i = 1; i < way.length; i++)
    lengths.push(lengths[i - 1] + Math.hypot(way[i].x - way[i - 1].x, way[i].z - way[i - 1].z));
  return lengths;
}

function along(way: Spot[], lengths: number[], metres: number): Spot {
  let i = lengths.findIndex((l) => l >= metres);
  if (i <= 0) i = i < 0 ? way.length - 1 : 1;
  const [a, b] = [way[i - 1] ?? way[0], way[i] ?? way[0]];
  const part =
    lengths[i] > lengths[i - 1] ? (metres - lengths[i - 1]) / (lengths[i] - lengths[i - 1]) : 1;
  return { x: a.x + (b.x - a.x) * part, y: a.y + (b.y - a.y) * part, z: a.z + (b.z - a.z) * part };
}

/** The angle of what is ahead; `null` at the end. */
function towards(way: Spot[], done: number, lengths = lengthsOf(way)): number | null {
  const [a, b] = [
    along(way, lengths, done),
    along(way, lengths, Math.min(done + AHEAD, lengths[lengths.length - 1])),
  ];
  return Math.hypot(b.x - a.x, b.z - a.z) < 0.25 ? null : Math.atan2(a.x - b.x, a.z - b.z);
}
