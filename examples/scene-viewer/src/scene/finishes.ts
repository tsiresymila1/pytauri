// The materials one can put on a building.
import concrete from "../assets/concrete_color.webp";
import brick from "../assets/finishes/brick.webp";
import granite from "../assets/finishes/granite.webp";
import grass from "../assets/finishes/grass.webp";
import gravel from "../assets/finishes/gravel.webp";
import marble from "../assets/finishes/marble.webp";
import oak from "../assets/finishes/oak.webp";
import parquet from "../assets/finishes/parquet.webp";
import paving from "../assets/finishes/paving.webp";
import slate from "../assets/finishes/slate.webp";
import stone from "../assets/finishes/stone.webp";
import terrazzo from "../assets/finishes/terrazzo.webp";
import plaster from "../assets/plaster_color.webp";
import tiles from "../assets/tiles_color.webp";
import larch from "../assets/wood_color.webp";

export type Finish = {
  id: string;
  name: string;
  /** The photo, and its size in reality, in metres. */
  picture?: string;
  metres?: number;
  color?: string;
  roughness: number;
  metalness?: number;
  glass?: boolean;
};

const photo = (id: string, name: string, picture: string, metres: number, roughness = 0.8) => ({
  id,
  name,
  picture,
  metres,
  roughness,
});

export const FINISHES: Finish[] = [
  photo("oak", "Oak boards", oak, 1.2, 0.6),
  photo("parquet", "Parquet", parquet, 3.4, 0.5),
  photo("larch", "Larch", larch, 1.6, 0.65),
  photo("brick", "Brick", brick, 1.7, 0.9),
  photo("stone", "Dry stone", stone, 2, 0.9),
  photo("concrete", "Concrete", concrete, 3, 0.85),
  photo("plaster", "Plaster", plaster, 3, 0.92),
  photo("marble", "Marble", marble, 1.5, 0.2),
  photo("granite", "Granite", granite, 2.3, 0.35),
  photo("terrazzo", "Terrazzo", terrazzo, 2, 0.35),
  photo("tiles", "Clay tiles", tiles, 3),
  photo("slate", "Slate", slate, 3, 0.6),
  photo("paving", "Paving", paving, 2.2, 0.85),
  photo("gravel", "Gravel", gravel, 2, 0.95),
  photo("grass", "Grass", grass, 4, 1),
  { id: "steel", name: "Steel", color: "#b9bec2", roughness: 0.3, metalness: 0.9 },
  { id: "brass", name: "Brass", color: "#c79a4b", roughness: 0.3, metalness: 0.9 },
  { id: "black-metal", name: "Black metal", color: "#25282b", roughness: 0.45, metalness: 0.5 },
  { id: "glass", name: "Glass", color: "#dfeae6", roughness: 0.04, glass: true },
];

const PAINT = "paint";

/** Paint of any colour: its id holds the colour, "paint#c04030". */
export const paintOf = (color: string): Finish => ({
  id: PAINT + color,
  name: `Paint ${color}`,
  color,
  roughness: 0.75,
});

export const finishOf = (id: string): Finish | undefined =>
  id.startsWith(PAINT + "#")
    ? paintOf(id.slice(PAINT.length))
    : FINISHES.find((finish) => finish.id === id);
