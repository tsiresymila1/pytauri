import { useEffect, useId, useRef, useState, type ReactNode } from "react";
import { Icon } from "./Icon";

/** A "?" button: click opens an explanation next to it. Escape or a click outside closes it. */
export function HelpPopover({ text, label = "Aide" }: { text: string; label?: string }) {
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLSpanElement>(null);
  const id = useId();
  useEffect(() => {
    if (!open) return;
    const onDown = (e: MouseEvent) => { if (!ref.current?.contains(e.target as Node)) setOpen(false); };
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") setOpen(false); };
    document.addEventListener("mousedown", onDown);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("mousedown", onDown);
      document.removeEventListener("keydown", onKey);
    };
  }, [open]);
  return (
    <span className="help" ref={ref}>
      <button
        type="button"
        className="help-btn"
        aria-label={label}
        aria-expanded={open}
        aria-controls={id}
        onClick={(e) => { e.preventDefault(); setOpen((o) => !o); }}
      >
        <Icon name="help" size={13} />
      </button>
      {open && <span role="tooltip" id={id} className="help-pop">{text}</span>}
    </span>
  );
}

/** Hover or keyboard-focus tooltip on any element. */
export function Tip({ text, children }: { text: string; children: ReactNode }) {
  return <span className="tip" data-tip={text} tabIndex={0}>{children}</span>;
}

/** An explanation box, always visible, for the top of a screen. */
export function Hint({ children, tone = "info" }: { children: ReactNode; tone?: "info" | "warn" }) {
  return (
    <div className={`hint hint-${tone}`} role={tone === "warn" ? "note" : undefined}>
      <Icon name={tone === "warn" ? "warning" : "help"} size={16} />
      <div>{children}</div>
    </div>
  );
}
