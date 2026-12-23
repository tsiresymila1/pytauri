// Outline icons on a 24 grid, stroked with currentColor (Fluent / SF Symbols style).
const PATHS = {
  dashboard: ["M4 4h7v8H4z", "M13 4h7v5h-7z", "M13 11h7v9h-7z", "M4 14h7v6H4z"],
  invoice: ["M6 3h8l5 5v13H6z", "M14 3v5h5", "M9 13h6", "M9 17h6"],
  journal: ["M5 4h10a3 3 0 0 1 3 3v13H8a3 3 0 0 1-3-3z", "M5 17a3 3 0 0 1 3-3h10", "M9 8h5"],
  contacts: ["M12 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8z", "M4.5 20.5c.6-3.6 3.6-5.5 7.5-5.5s6.9 1.9 7.5 5.5"],
  bank: ["M3 9.5 12 4l9 5.5", "M4.5 9.5v9h15v-9", "M8 12.5v4.5", "M12 12.5v4.5", "M16 12.5v4.5", "M3 20.5h18"],
  reports: ["M4 20.5h16", "M7 17V11", "M12 17V6", "M17 17v-4"],
  company: ["M4 20.5V8l8-4.5 8 4.5v12.5", "M9.5 20.5v-5h5v5", "M8 11h1.5", "M14.5 11H16"],
  plus: ["M12 5v14", "M5 12h14"],
  pdf: ["M6 3h8l5 5v13H6z", "M14 3v5h5", "M12 11v6", "M9.5 14.5 12 17l2.5-2.5"],
  check: ["M5 12.5l4.5 4.5L19 7.5"],
  download: ["M12 4v11", "M7.5 10.5 12 15l4.5-4.5", "M5 19.5h14"],
  upload: ["M12 15V4", "M7.5 8.5 12 4l4.5 4.5", "M5 19.5h14"],
  close: ["M6 6l12 12", "M18 6 6 18"],
  trash: ["M4.5 7h15", "M9.5 7V4.5h5V7", "M6.5 7l1 13h9l1-13"],
  up: ["M4 16l5-5 4 4 7-7", "M14 8h6v6"],
  warning: ["M12 4 3 19.5h18z", "M12 10v4", "M12 16.8v.2"],
  calendar: ["M4 6h16v14H4z", "M4 10h16", "M8 3.5V7", "M16 3.5V7"],
  lock: ["M6 11h12v9H6z", "M8.5 11V8a3.5 3.5 0 0 1 7 0v3"],
  percent: ["M19 5 5 19", "M7 8.5a1.5 1.5 0 1 0 0-.01", "M17 15.5a1.5 1.5 0 1 0 0-.01"],
  link: ["M10 14 14 10", "M8.5 12.5 6.5 14.5a3 3 0 0 0 4.2 4.2l2-2", "M15.5 11.5l2-2a3 3 0 0 0-4.2-4.2l-2 2"],
  edit: ["M4 20h4L19 9l-4-4L4 16z", "M13.5 6.5l4 4"],
  money: ["M3 7h18v10H3z", "M12 9.5a2.5 2.5 0 1 0 0 5 2.5 2.5 0 0 0 0-5z", "M6.5 12h.01", "M17.5 12h.01"],
  sun: ["M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8z", "M12 2.5v2", "M12 19.5v2", "M4.6 4.6l1.4 1.4", "M18 18l1.4 1.4", "M2.5 12h2", "M19.5 12h2", "M4.6 19.4 6 18", "M18 6l1.4-1.4"],
  moon: ["M20 14.5A8 8 0 1 1 9.5 4a6.5 6.5 0 0 0 10.5 10.5z"],
  sliders: ["M4 7h9", "M17 7h3", "M4 17h3", "M11 17h9", "M13 4.5v5", "M7 14.5v5"],
  eye: ["M2.5 12S6 5.5 12 5.5 21.5 12 21.5 12 18 18.5 12 18.5 2.5 12 2.5 12z", "M12 14.8a2.8 2.8 0 1 0 0-5.6 2.8 2.8 0 0 0 0 5.6z"],
  list: ["M9 6.5h11", "M9 12h11", "M9 17.5h11", "M4.5 6.5h.01", "M4.5 12h.01", "M4.5 17.5h.01"],
  book: ["M4 5.5A1.5 1.5 0 0 1 5.5 4H20v14H5.5A1.5 1.5 0 0 0 4 19.5z", "M4 19.5A1.5 1.5 0 0 0 5.5 21H20v-3"],
} as const;

export type IconName = keyof typeof PATHS;

export function Icon({ name, size = 18, title }: { name: IconName; size?: number; title?: string }) {
  return (
    <svg className="icon" width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor"
      strokeWidth={1.6} strokeLinecap="round" strokeLinejoin="round" aria-hidden={title ? undefined : true} role={title ? "img" : undefined}>
      {title && <title>{title}</title>}
      {PATHS[name].map((d, i) => <path key={i} d={d} />)}
    </svg>
  );
}
