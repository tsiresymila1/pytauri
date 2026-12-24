import { HelpPopover } from "./help";
import { useCallback, useEffect, useRef, useState, type KeyboardEvent as ReactKeyboardEvent, type ReactNode } from "react";
import { Icon, type IconName } from "./Icon";

import { focusPage } from "./focus";
import { getPageSize } from "./prefs";

/** A list loaded one page at a time from the backend: `load(page, size)` gives {rows, total, ...}.
 *  `data` is the current page's rows, `raw` the whole answer (totals of the list), `pager` the controls. */
export function usePagedLoad<T, X = object>(
  load: (page: number, size: number) => Promise<{ rows: T[]; total: number } & X>,
  deps: unknown[] = [],
) {
  const size = getPageSize();
  const [page, setPage] = useState(() => focusPage(size));
  // a new year or filter starts on the first page (not the first render: a search opens its own page)
  const key = JSON.stringify(deps);
  const last = useRef(key);
  useEffect(() => {
    if (last.current !== key) {
      last.current = key;
      setPage(0);
    }
  }, [key]);
  const res = useLoad(() => load(page, size), [...deps, page]);
  const total = res.data?.total ?? 0;
  const pages = Math.max(1, Math.ceil(total / size));
  useEffect(() => {
    if (res.data && page >= pages) setPage(pages - 1); // not before the total is known
  }, [res.data, page, pages]);
  const pager = total > size ? (
    <nav className="pager" aria-label="Pages">
      <span className="muted">{total} lignes · page {page + 1} / {pages}</span>
      <Button variant="subtle" disabled={page === 0} onClick={() => setPage(page - 1)}>Précédent</Button>
      <Button variant="subtle" disabled={page >= pages - 1} onClick={() => setPage(page + 1)}>Suivant</Button>
    </nav>
  ) : null;
  return {
    data: res.data ? res.data.rows : null,
    raw: res.data ?? null, // the whole answer: the rows of the page plus any list totals
    total,
    error: res.error,
    reload: res.reload,
    pager,
  };
}

/** Pages a list: `rows` is the current page, `pager` the controls (none when one page). */
export function usePaging<T>(items: T[] | null | undefined, size = getPageSize()) {
  const [page, setPage] = useState(() => focusPage(size));
  const all = items ?? [];
  const pages = Math.max(1, Math.ceil(all.length / size));
  const current = Math.min(page, pages - 1);
  const rows = all.slice(current * size, current * size + size);
  const pager = all.length > size ? (
    <nav className="pager" aria-label="Pages">
      <span className="muted">{all.length} lignes · page {current + 1} / {pages}</span>
      <Button variant="subtle" disabled={current === 0} onClick={() => setPage(current - 1)}>Précédent</Button>
      <Button variant="subtle" disabled={current >= pages - 1} onClick={() => setPage(current + 1)}>Suivant</Button>
    </nav>
  ) : null;
  return { rows, pager };
}

/** Loads data with `load`; `reload()` after a write. */
export function useLoad<T>(load: () => Promise<T>, deps: unknown[] = []) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);
  const reload = useCallback(() => {
    load().then((d) => { setData(d); setError(null); }, (e: unknown) => setError(String(e)));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps);
  useEffect(() => { reload(); }, [reload]);
  return { data, error, reload };
}

export function Button(
  { variant = "default", ...props }: React.ButtonHTMLAttributes<HTMLButtonElement> & { variant?: "default" | "primary" | "subtle" },
) {
  return <button type="button" {...props} className={`btn btn-${variant} ${props.className ?? ""}`} />;
}

export function Field({ label, children, wide, help }: {
  label: string; children: ReactNode; wide?: boolean; help?: string;
}) {
  return (
    <label className={`field${wide ? " wide" : ""}`}>
      <span className="field-label">
        {label}
        {help && <HelpPopover text={help} label={`Aide : ${label}`} />}
      </span>
      {children}
    </label>
  );
}

export function Card({ title, icon, actions, children, className = "" }: {
  title?: string; icon?: IconName; actions?: ReactNode; children: ReactNode; className?: string;
}) {
  return (
    <section className={`card ${className}`}>
      {(title || actions) && (
        <header className="card-head">
          {title && (
            <h2>
              {icon && <span className="card-icon"><Icon name={icon} size={16} /></span>}
              {title}
            </h2>
          )}
          {actions && <div className="card-actions">{actions}</div>}
        </header>
      )}
      {children}
    </section>
  );
}

export function Stat({ label, value, tone, icon }: {
  label: string; value: string; tone?: "good" | "bad"; icon?: IconName;
}) {
  return (
    <div className={`stat ${tone ?? ""}`}>
      {icon && <span className="stat-icon"><Icon name={icon} size={18} /></span>}
      <span className="stat-label">{label}</span>
      <span className="stat-value">{value}</span>
    </div>
  );
}

export function Notice({ children }: { children: ReactNode }) {
  return (
    <div className="notice" role="alert">
      <Icon name="warning" size={16} />
      <span>{children}</span>
    </div>
  );
}

export function Empty({ children, icon = "book" }: { children: ReactNode; icon?: IconName }) {
  return (
    <div className="empty">
      <span className="empty-icon"><Icon name={icon} size={22} /></span>
      <p>{children}</p>
    </div>
  );
}

/** A native-style sheet over the window: Escape or the close button dismisses it. */
export function Dialog({ title, onClose, children, wide }: {
  title: string; onClose: () => void; children: ReactNode; wide?: boolean;
}) {
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);
  return (
    <div className="scrim" onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      <div className={`dialog ${wide ? "wide" : ""}`} role="dialog" aria-modal="true" aria-label={title}>
        <header className="dialog-head">
          <h2>{title}</h2>
          <Button variant="subtle" className="btn-icon" onClick={onClose} aria-label="Fermer">
            <Icon name="close" size={16} />
          </Button>
        </header>
        {children}
      </div>
    </div>
  );
}

/** Keyboard entry in a form with lines (a grid): Enter goes to the next field of the grid,
 *  Ctrl/Cmd+Enter saves the form. Enter in the header fields keeps its normal meaning. */
export function gridKeys(e: ReactKeyboardEvent<HTMLFormElement>) {
  if (e.key !== "Enter") return;
  if (e.metaKey || e.ctrlKey) {
    e.preventDefault();
    e.currentTarget.requestSubmit();
    return;
  }
  const target = e.target;
  if (!(target instanceof HTMLInputElement || target instanceof HTMLSelectElement)) return;
  if (!target.closest("tbody")) return;
  const fields = Array.from(e.currentTarget.querySelectorAll<HTMLElement>("tbody input, tbody select"));
  const next = fields[fields.indexOf(target) + 1];
  if (next) {
    e.preventDefault();
    next.focus();
  }
}

/** Adds a catalogue item to a lines table: the item's label, price and VAT fill a new line. */
export function ProductPick<T extends { id: number; code: string; label: string }>({ products, onPick }: {
  products: T[]; onPick: (product: T) => void;
}) {
  if (products.length === 0) return null;
  return (
    <select aria-label="Ajouter un article du catalogue" value="" onChange={(e) => {
      const p = products.find((x) => String(x.id) === e.target.value);
      if (p) onPick(p);
    }}>
      <option value="">+ Article du catalogue</option>
      {products.map((p) => <option key={p.id} value={p.id}>{p.code} · {p.label}</option>)}
    </select>
  );
}

/** Segmented control: the tabs of a section. */
export function Segmented<T extends string>({ value, onChange, options }: {
  value: T; onChange: (v: T) => void; options: { id: T; label: string; icon?: IconName }[];
}) {
  return (
    <div className="segmented" role="tablist">
      {options.map((o) => (
        <button key={o.id} role="tab" aria-selected={value === o.id} className={value === o.id ? "on" : ""}
          onClick={() => onChange(o.id)}>
          {o.icon && <Icon name={o.icon} size={15} />}
          {o.label}
        </button>
      ))}
    </div>
  );
}

/** Revenue and expense bars per month, in plain HTML: fixed height, theme colours. */
export function MonthlyBars({ data }: { data: { label: string; a: number; b: number }[] }) {
  const max = Math.max(1, ...data.flatMap((d) => [d.a, d.b]));
  const pct = (v: number) => (v > 0 ? Math.max(2, (v / max) * 100) : 0);
  return (
    <div className="chart" role="img" aria-label="Recettes et charges par mois">
      {data.map((d) => (
        <div className="chart-col" key={d.label}>
          <div className="chart-bars">
            <span className="chart-bar in" style={{ height: `${pct(d.a)}%` }} title={`${d.label} · recettes ${(d.a / 100).toFixed(2)} €`} />
            <span className="chart-bar out" style={{ height: `${pct(d.b)}%` }} title={`${d.label} · charges ${(d.b / 100).toFixed(2)} €`} />
          </div>
          <span className="chart-label">{d.label}</span>
        </div>
      ))}
    </div>
  );
}
export { Hint, HelpPopover, Tip } from "./help";

/** Shows a short message at the bottom of the window: a success, or an error that stays longer. */
export function notify(message: string, tone: "ok" | "error" = "ok") {
  window.dispatchEvent(new CustomEvent("app:toast", { detail: { message, tone } }));
}

/** Mounted once in the workspace: listens for `notify` and shows the messages in turn. */
export function Toaster() {
  const [items, setItems] = useState<{ id: number; message: string; tone: "ok" | "error" }[]>([]);
  useEffect(() => {
    let next = 1;
    const onToast = (e: Event) => {
      const detail = (e as CustomEvent<{ message: string; tone: "ok" | "error" }>).detail;
      const id = next++;
      setItems((xs) => [...xs.slice(-3), { id, ...detail }]);
      window.setTimeout(() => setItems((xs) => xs.filter((x) => x.id !== id)), detail.tone === "error" ? 7000 : 3500);
    };
    window.addEventListener("app:toast", onToast);
    return () => window.removeEventListener("app:toast", onToast);
  }, []);
  return (
    <div className="toaster" role="status" aria-live="polite">
      {items.map((i) => (
        <div key={i.id} className={`toast toast-${i.tone}`}>
          <Icon name={i.tone === "error" ? "warning" : "check"} size={16} />
          <span>{i.message}</span>
        </div>
      ))}
    </div>
  );
}
