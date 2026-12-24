// What can be put around a building. The models are in assets/library.
import { PLANTS } from "./plants";
import { STREETS } from "./streets";
import { LAMPS, SHAPES, shapeOf } from "./shapes";

const MODELS = import.meta.glob<string>("../assets/library/*.glb", {
  query: "?url",
  import: "default",
  eager: true,
});
const PICTURES = import.meta.glob<string>("../assets/library/*.webp", {
  import: "default",
  eager: true,
});

export const GROUPS: { name: string; kinds: Record<string, string> }[] = [
  { name: "Lights", kinds: LAMPS },
  {
    name: "Plants",
    kinds: {
      tree: "Tree",
      "wide-tree": "Wide tree",
      hedge: "Hedge",
      "potted-plant": "Potted plant",
      planter: "Planter",
      ...PLANTS,
    },
  },
  {
    name: "People",
    kinds: {
      "person-standing": "Standing",
      "person-walking": "Walking",
      woman: "In a dress",
      child: "Child",
    },
  },
  {
    name: "Outside",
    kinds: {
      car: "Car",
      "street-lamp": "Street lamp",
      bench: "Bench",
      "garden-set": "Garden set",
      "picnic-table": "Picnic table",
    },
  },
  {
    name: "Inside",
    kinds: {
      sofa: "Sofa",
      armchair: "Armchair",
      "lounge-chair": "Lounge chair",
      "coffee-table": "Coffee table",
      "dining-table": "Dining table",
      "dining-chair": "Dining chair",
      cabinet: "Cabinet",
    },
  },
];

GROUPS.push({ name: "Surroundings", kinds: STREETS }, { name: "Shapes", kinds: SHAPES });

/** The kind of a model of the user: "file:/a/chair.glb". */
export const FILE = "file:";

export const modelOf = (kind: string) => MODELS[`../assets/library/${kind}.glb`];
export const pictureOf = (kind: string) => PICTURES[`../assets/library/${kind}.webp`];

export function nameOf(kind: string) {
  if (kind.startsWith(FILE)) return kind.split(/[\\/]/).at(-1)!;
  return (
    GROUPS.map((group) => group.kinds[kind] ?? group.kinds[shapeOf(kind)]).find(Boolean) ?? kind
  );
}
