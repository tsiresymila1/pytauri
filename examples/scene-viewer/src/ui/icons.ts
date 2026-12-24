// The icons, from lucide.dev (ISC licence): `<button data-icon="ruler">`.
import {
  Aperture,
  Armchair,
  ChevronDown,
  Circle,
  Clapperboard,
  createElement,
  Footprints,
  FolderOpen,
  Hand,
  Info,
  Maximize,
  MousePointer2,
  PaintRoller,
  PanelLeft,
  Pause,
  Redo2,
  Rotate3d,
  Ruler,
  Camera,
  Sun,
  Table2,
  TreePine,
  Undo2,
  X,
  ZoomIn,
  SquareSplitHorizontal,
} from "lucide";

const ICONS = {
  aperture: Aperture,
  armchair: Armchair,
  camera: Camera,
  down: ChevronDown,
  record: Circle,
  film: Clapperboard,
  walk: Footprints,
  open: FolderOpen,
  hand: Hand,
  info: Info,
  screen: Maximize,
  arrow: MousePointer2,
  paint: PaintRoller,
  sidebar: PanelLeft,
  pause: Pause,
  redo: Redo2,
  turn: Rotate3d,
  ruler: Ruler,
  cut: SquareSplitHorizontal,
  sun: Sun,
  table: Table2,
  tree: TreePine,
  undo: Undo2,
  close: X,
  zoom: ZoomIn,
};

export type IconName = keyof typeof ICONS;

export const icon = (name: IconName) =>
  createElement(ICONS[name], {
    width: 18,
    height: 18,
    "stroke-width": 1.75,
    "aria-hidden": "true",
  });

export function drawIcons() {
  for (const element of document.querySelectorAll<HTMLElement>("[data-icon]"))
    element.prepend(icon(element.dataset.icon as IconName));
}
