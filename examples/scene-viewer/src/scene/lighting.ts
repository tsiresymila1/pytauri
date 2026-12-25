// Which lamp for which room: a kitchen is not lit as a bedroom. Python says where they go.
import type { Building } from "../building";
import * as THREE from "three/webgpu";
import { type Placed, placed } from "./placed";

type Room = Building["rooms"][number];
type Use = { warmth: number; bright: number; spot?: boolean };

const USES: [RegExp, Use][] = [
  [/kitchen|cuisin/i, { warmth: 3600, bright: 1.25 }],
  [/\bwc\b|toilet|bath|shower|\bsdb\b|salle d.eau|douche|bain/i, { warmth: 3800, bright: 1.1 }],
  [
    /garage|cellar|cave|sous.?sol|d[eé]bar|store|storage|local|technical/i,
    { warmth: 4200, bright: 0.8 },
  ],
  [/office|bureau|study/i, { warmth: 4000, bright: 1.2 }],
  [/hall|corridor|co?uloir|entr|stair|escalier|landing/i, { warmth: 3000, bright: 0.75 }],
  [/bed|chamb|\bcha? ?\d|suite/i, { warmth: 2600, bright: 0.75 }],
  [/living|salon|s[eé]jour|\bsal\b|dining|manger/i, { warmth: 2800, bright: 1.1 }],
];
const USUAL: Use = { warmth: 3000, bright: 1 };
const OUTSIDE: Use = { warmth: 2700, bright: 0.9, spot: true };
const REACH = 10; // m2 that a bulb of power 1 lights well

function useOf({ name, outside }: Room): Use {
  if (outside) return OUTSIDE;
  return USES.find(([words]) => words.test(name))?.[1] ?? USUAL;
}

/** The lamps of all the rooms that the building knows. */
export function lampsOf(rooms: Room[]): Placed[] {
  return rooms.flatMap((room) => {
    const { warmth, bright, spot } = useOf(room);
    const lights = (room.lights ?? []) as [number, number, number][];
    const each = Math.min(1.8, Math.max(0.45, room.area / lights.length / REACH));
    return lights.map(([x, y, z]) =>
      placed(spot ? "lamp:spot" : "lamp:bulb", {
        position: new THREE.Vector3(x, z, -y),
        power: Math.round(each * bright * 100) / 100,
        warmth,
      }),
    );
  });
}
