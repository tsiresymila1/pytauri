// The building that is open, and what is selected in it.
import type * as api from "./client/apiClient";

export type OpenScene = Awaited<ReturnType<typeof api.sceneSample>>;
export type Building = NonNullable<OpenScene["building"]>;
export type Element = Building["elements"][number];

const ENCLOSING = ["Wall", "CurtainWall", "Roof", "Window", "Door"];

/** What the building itself is made of: its land may be ten times larger. */
export function envelope({ elements }: Building): Set<number> {
  const walls = elements.filter((e) => ENCLOSING.includes(e.kind));
  return new Set((walls.length ? walls : elements).map((e) => e.id));
}

type Listener = (element: Element | null) => void;

/** One element at most. Whoever changes it, the view and the panels follow. */
export class Selection {
  private readonly listeners: Listener[] = [];
  private elements: Element[] = [];

  reset(elements: Element[]) {
    this.elements = elements;
    this.set(null);
  }

  set(id: number | null) {
    const element = id === null ? null : this.elements[id];
    for (const listener of this.listeners) listener(element);
  }

  onChange(listener: Listener) {
    this.listeners.push(listener);
  }
}

/** FurnishingElement → Furnishing element */
export const readable = (name: string) =>
  name.replace(/([a-z])([A-Z])/g, (_, a: string, b: string) => `${a} ${b.toLowerCase()}`);
