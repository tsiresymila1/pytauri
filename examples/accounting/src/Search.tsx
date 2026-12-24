import { useEffect, useRef, useState } from "react";
import { api, fmt, type Hit } from "./api";

/** The search field of the app bar (Cmd/Ctrl+F or K): a result opens its screen. */
export function Search({ onPick }: { onPick: (hit: Hit) => void }) {
  const [text, setText] = useState("");
  const [hits, setHits] = useState<Hit[]>([]);
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(0);
  const input = useRef<HTMLInputElement>(null);
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && ["f", "k"].includes(e.key.toLowerCase())) {
        e.preventDefault();
        input.current?.focus();
        input.current?.select();
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);
  useEffect(() => {
    let stale = false; // an older answer must not replace a newer one
    const timer = setTimeout(() => {
      api.search(text).then((found) => { if (!stale) { setHits(found); setActive(0); } }, () => setHits([]));
    }, 150);
    return () => { stale = true; clearTimeout(timer); };
  }, [text]);

  const pick = (hit: Hit) => {
    setOpen(false);
    setText("");
    input.current?.blur();
    onPick(hit);
  };
  return (
    <div className="search">
      <input ref={input} type="search" value={text} placeholder="Rechercher  ⌘F" aria-label="Rechercher"
        onChange={(e) => { setText(e.target.value); setOpen(true); }}
        onFocus={() => setOpen(true)} onBlur={() => setOpen(false)}
        onKeyDown={(e) => {
          if (e.key === "Escape") input.current?.blur();
          if (e.key === "ArrowDown") { e.preventDefault(); setActive((i) => Math.min(i + 1, hits.length - 1)); }
          if (e.key === "ArrowUp") { e.preventDefault(); setActive((i) => Math.max(i - 1, 0)); }
          if (e.key === "Enter" && hits[active]) pick(hits[active]);
        }} />
      {open && text.trim().length >= 2 && (
        <div className="popup search-results" role="listbox">
          {hits.length === 0 && <p className="muted">Aucun résultat.</p>}
          {hits.map((h, i) => (
            <button key={i} type="button" role="option" aria-selected={i === active}
              className={`search-hit ${i === active ? "on" : ""}`}
              // mouse down, not click: the field's blur would close the list first
              onMouseDown={(e) => { e.preventDefault(); pick(h); }}>
              <span className="tag">{h.kind}</span>
              <span className="search-text"><strong>{h.title}</strong><small>{[h.subtitle, h.date].filter(Boolean).join(" · ")}</small></span>
              {h.amount !== null && <span className="num">{fmt(h.amount)}</span>}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
