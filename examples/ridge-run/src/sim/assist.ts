// Power steering: it finishes the gesture of the player, and never makes one. Without a hand
// on the wheel, the car goes straight, into the rail if need be; the pedals are the player's.
import { angleToRoad } from "./autopilot";
import { type Car, clamp, type Input } from "./car";
import { ROAD } from "./track";

export type Difficulty = "easy" | "medium" | "hard";

/** `share`: of the steering that is corrected; `boost`: how far beyond the gesture, at most;
 * `lanes`: metres from the centre, the line it aims at is never further. */
type Help = { share: number; boost: number; lanes: number };
const HELP: Record<Difficulty, Help> = {
  easy: { share: 0.9, boost: 2.4, lanes: 2.8 },
  medium: { share: 0.5, boost: 1.6, lanes: 4 },
  hard: { share: 0.15, boost: 1.2, lanes: 5 },
};
const FREE = 0.4; // of steering that stays the player's, to change lane; less and less near the edge
const EDGE = 3; // metres

export class Assist {
  private readonly help: Help;
  private readonly out: Input = { throttle: 0, brake: 0, steer: 0, handbrake: false };

  constructor(difficulty: Difficulty) {
    this.help = HELP[difficulty];
  }

  /** The input of the player, with its steering corrected. */
  correct(car: Car, input: Input): Input {
    const out = Object.assign(this.out, input);
    const asked = Math.abs(input.steer);
    if (asked === 0 || input.handbrake || car.forward < 3) return out;
    const side = Math.sign(input.steer);
    const { share, boost, lanes } = this.help;
    const lane = clamp(car.offset, -lanes, lanes);
    const right = angleToRoad(car, car.forward, lane) * 4 * side; // what the bend needs, on that side
    const room = clamp((ROAD - car.offset * side) / EDGE, 0, 1);
    const best = clamp(right, Math.min(asked, FREE * room), Math.min(1, asked * boost));
    out.steer = side * (asked + (best - asked) * share);
    return out;
  }
}
