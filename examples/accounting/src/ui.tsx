import { useCallback, useEffect, useState, type ReactNode } from "react";
import { Icon, type IconName } from "./Icon";

/** Pages a list: `rows` is the current page, `pager` the controls (none when one page). */
export function usePaging<T>(items: T[] | null | undefined, size = 25) {
  const [page, setPage] = useState(0);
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

export function Field({ label, children, wide }: { label: string; children: ReactNode; wide?: boolean }) {
  return (
    <label className={`field${wide ? " wide" : ""}`}>
      <span>{label}</span>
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
