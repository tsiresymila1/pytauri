import { useEffect, useMemo, useState, type FormEvent } from "react";
import { api, fmt, JOURNALS, parseCents, today, type Account, type Axis, type Entry, type EntryLine } from "../api";
import { Icon } from "../Icon";
import { Button, Card, Dialog, Empty, Field, gridKeys, Hint, Notice, useLoad, usePagedLoad, notify } from "../ui";

type Row = { code: string; debit: string; credit: string };
const blank = (): Row => ({ code: "", debit: "", credit: "" });

export function Journal({ year, canWrite = true }: { year: string; canWrite?: boolean }) {
  const entries = usePagedLoad((page, size) => api.entries(year, page, size), [year]);
  const accounts = useLoad(() => api.accounts(), []);
  const settings = useLoad(() => api.settings(), []);
  const analytics = settings.data?.analytics === "true";
  const axes = useLoad(() => (analytics ? api.axes() : Promise.resolve([] as Axis[])), [analytics]);
  const [creating, setCreating] = useState(false);
  const [splitting, setSplitting] = useState<{ entry: Entry; line: EntryLine } | null>(null);

  useEffect(() => {
    const open = () => setCreating(true);
    window.addEventListener("app:new", open);
    return () => window.removeEventListener("app:new", open);
  }, []);

  return (
    <>
      {creating && (
        <NewEntry accounts={accounts.data ?? []} year={year}
          onDone={() => { setCreating(false); entries.reload(); }} onCancel={() => setCreating(false)} />
      )}
      {splitting && (
        <SplitLine entry={splitting.entry} line={splitting.line} axes={axes.data ?? []}
          onDone={() => { setSplitting(null); entries.reload(); }} onCancel={() => setSplitting(null)} />
      )}
      <Card title={`Journal ${year}`} icon="journal" actions={
        <>
          <Button onClick={() => api.exportCsv("entries", year)}><Icon name="download" size={16} />Exporter CSV</Button>
        </>
      }>
        {entries.error && <Notice>{entries.error}</Notice>}
        {entries.data?.length === 0 && <Empty icon="journal">Aucune écriture pour {year}.</Empty>}
        <Hint>
          Chaque écriture est équilibrée : le total débit égale le total crédit. Pour un journal, « VT » = ventes,
          « AC » = achats, « BQ » = banque, « OD » = opérations diverses. Le bouton « Répartir » affecte une ligne à des
          sections analytiques (disponible si le module analytique est activé).
        </Hint>
        <div className="entries">
          {(entries.data ?? []).map((e: Entry) => (
            <article key={e.id} className="entry">
              <header>
                <time>{e.date}</time>
                <span className="tag">{e.journal}</span>
                <strong>{e.label}</strong>
                {e.reference && <span className="muted">{e.reference}</span>}
              </header>
              <table className="table compact">
                <tbody>
                  {e.lines.map((l, i) => (
                    <tr key={i}>
                      <td className="code">{l.code}</td>
                      <td>
                        {l.name}
                        {analytics && l.analytic.length > 0 && (
                          <div className="muted analytic-parts">
                            {l.analytic.map((a) => `${a.axis} ${a.section} : ${fmt(Math.abs(a.amount))}`).join(" · ")}
                          </div>
                        )}
                      </td>
                      <td className="num">{l.debit ? fmt(l.debit) : ""}</td>
                      <td className="num">{l.credit ? fmt(l.credit) : ""}</td>
                      <td className="row-actions">
                        {analytics && canWrite && axes.data && axes.data.length > 0 && (
                          <Button onClick={() => setSplitting({ entry: e, line: l })} aria-label={`Répartir la ligne ${l.code}`}>
                            Répartir
                          </Button>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </article>
          ))}
        </div>
        {entries.pager}
      </Card>
    </>
  );
}

function NewEntry({ accounts, year, onDone, onCancel }: {
  accounts: Account[]; year: string; onDone: () => void; onCancel: () => void;
}) {
  const [date, setDate] = useState(year === new Date().getFullYear().toString() ? today() : `${year}-01-01`);
  const [label, setLabel] = useState("");
  const [reference, setReference] = useState("");
  const [journal, setJournal] = useState("OD");
  const [rows, setRows] = useState<Row[]>([blank(), blank()]);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const totals = useMemo(() => {
    const d = rows.reduce((s, r) => s + (parseCents(r.debit) || 0), 0);
    const c = rows.reduce((s, r) => s + (parseCents(r.credit) || 0), 0);
    return { d, c, balanced: d === c && d > 0 };
  }, [rows]);

  const set = (i: number, patch: Partial<Row>) =>
    setRows((rs) => rs.map((r, j) => (j === i ? { ...r, ...patch } : r)));

  async function submit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setBusy(true);
    try {
      await api.entryPost({
        date, label, reference, journal,
        lines: rows.filter((r) => r.code).map((r) => ({
          code: r.code, debit: parseCents(r.debit) || 0, credit: parseCents(r.credit) || 0,
        })),
      });
      notify("Écriture enregistrée.");
      onDone();
    } catch (err) {
      setError(String(err));
    } finally {
      setBusy(false);
    }
  }

  // saisie au clavier : Entrée passe à la case suivante, Ctrl/Cmd+Entrée enregistre

  // équilibrage rapide : la différence va sur une ligne vide ou ajoute une ligne
  const balance = () => {
    const diff = totals.d - totals.c;
    if (diff === 0) return;
    const side = diff > 0 ? "credit" : "debit";
    const amount = Math.abs(diff) / 100;
    const text = amount.toFixed(2).replace(".", ",");
    const empty = rows.findIndex((r) => r.code && !r.debit && !r.credit);
    if (empty >= 0) set(empty, { [side]: text } as Partial<Row>);
    else setRows([...rows, { code: "", debit: side === "debit" ? text : "", credit: side === "credit" ? text : "" }]);
  };

  return (
    <Card title="Nouvelle écriture" icon="journal">
      <form className="form" onSubmit={submit} onKeyDown={gridKeys}>
        {error && <Notice>{error}</Notice>}
        <div className="grid-3">
          <Field label="Date" help="Date de l’écriture. Elle doit être dans un exercice ouvert."><input type="date" value={date} onChange={(e) => setDate(e.target.value)} required /></Field>
          <Field label="Libellé" help="Ce que décrit l’écriture (ex. Loyer mars)."><input value={label} onChange={(e) => setLabel(e.target.value)} required autoFocus /></Field>
          <Field label="Journal" help="VT ventes, AC achats, BQ banque, OD opérations diverses.">
            <select value={journal} onChange={(e) => setJournal(e.target.value)}>
              {Object.entries(JOURNALS).map(([code, label]) => <option key={code} value={code}>{code} · {label}</option>)}
            </select>
          </Field>
          <Field label="Référence" help="Numéro de pièce (facture, relevé…), pour retrouver le justificatif."><input value={reference} onChange={(e) => setReference(e.target.value)} /></Field>
        </div>
        <table className="table">
          <thead><tr><th>Compte</th><th className="num">Débit</th><th className="num">Crédit</th><th /></tr></thead>
          <tbody>
            {rows.map((r, i) => (
              <tr key={i}>
                <td>
                  <select value={r.code} onChange={(e) => set(i, { code: e.target.value })} aria-label="Compte">
                    <option value="">Choisir…</option>
                    {accounts.map((a) => <option key={a.code} value={a.code}>{a.code} · {a.name}</option>)}
                  </select>
                </td>
                <td><input className="num" inputMode="decimal" placeholder="0,00" value={r.debit}
                  onChange={(e) => set(i, { debit: e.target.value, credit: e.target.value ? "" : r.credit })} /></td>
                <td><input className="num" inputMode="decimal" placeholder="0,00" value={r.credit}
                  onChange={(e) => set(i, { credit: e.target.value, debit: e.target.value ? "" : r.debit })} /></td>
                <td>{rows.length > 2 && <Button variant="subtle" onClick={() => setRows(rows.filter((_, j) => j !== i))} aria-label="Supprimer la ligne"><Icon name="trash" size={16} /></Button>}</td>
              </tr>
            ))}
          </tbody>
          <tfoot>
            <tr>
              <td>
                <Button variant="subtle" onClick={() => setRows([...rows, blank()])}><Icon name="plus" size={15} />Ligne</Button>
                {!totals.balanced && totals.d !== totals.c && <Button variant="subtle" onClick={balance}>Équilibrer</Button>}
              </td>
              <td className="num">{fmt(totals.d)}</td>
              <td className="num">{fmt(totals.c)}</td>
              <td className={totals.balanced ? "good" : "bad"}>{totals.balanced ? "Équilibré" : "Déséquilibré"}</td>
            </tr>
          </tfoot>
        </table>
        <footer className="form-actions">
          <Button onClick={onCancel}>Annuler</Button>
          <Button variant="primary" type="submit" disabled={busy || !totals.balanced}><Icon name="check" size={16} />Enregistrer</Button>
        </footer>
      </form>
    </Card>
  );
}

/** Share one journal line between the sections of each axis. Each axis must add up to the line. */
function SplitLine({ entry, line, axes, onDone, onCancel }: {
  entry: Entry; line: EntryLine; axes: Axis[]; onDone: () => void; onCancel: () => void;
}) {
  const amount = line.debit || line.credit; // cents, always positive here
  const sign = line.debit ? 1 : -1;
  // text cells per axis and section, prefilled from the existing parts (units)
  const [cells, setCells] = useState<Record<string, Record<string, string>>>(() => {
    const init: Record<string, Record<string, string>> = {};
    for (const a of axes) {
      init[a.code] = {};
      for (const sec of a.sections) {
        const part = line.analytic.find((p) => p.axis === a.code && p.section === sec.code);
        init[a.code][sec.code] = part ? (Math.abs(part.amount) / 100).toFixed(2).replace(".", ",") : "";
      }
    }
    return init;
  });
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const sumOf = (axis: string) =>
    Object.values(cells[axis] ?? {}).reduce((s, v) => s + (v.trim() ? parseCents(v) || 0 : 0), 0);

  async function save(e: FormEvent) {
    e.preventDefault();
    setError(null);
    const todo: { axis: string; parts: { section: string; amount: number }[] }[] = [];
    for (const a of axes) {
      const parts: { section: string; amount: number }[] = [];
      for (const [section, v] of Object.entries(cells[a.code] ?? {})) {
        if (!v.trim()) continue;
        const c = parseCents(v);
        if (Number.isNaN(c) || c < 0) {
          setError(`Montant invalide sur ${a.name} : ${section}.`);
          return;
        }
        if (c > 0) parts.push({ section, amount: sign * c });
      }
      const total = parts.reduce((s, p) => s + Math.abs(p.amount), 0);
      if (parts.length === 0) continue;
      if (total !== amount) {
        setError(`${a.name} : les parts font ${fmt(total)}, il faut ${fmt(amount)} (le montant de la ligne).`);
        return;
      }
      todo.push({ axis: a.code, parts });
    }
    if (todo.length === 0) {
      setError("Saisissez au moins une section.");
      return;
    }
    setBusy(true);
    try {
      for (const t of todo) await api.allocateLine(line.id, t.axis, t.parts);
      onDone();
    } catch (err) {
      setError(String(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Dialog title="Répartir une ligne" onClose={onCancel} wide>
      <p>
        <span className="code">{line.code}</span> {line.name} · {entry.date} · {entry.label}
        <br />
        <strong>{fmt(amount)}</strong> à répartir sur chaque axe.
      </p>
      <Hint>
        Pour chaque axe, saisissez le montant de chaque section. La somme doit égaler le montant de la ligne.
        Laissez un axe vide pour ne pas le répartir.
      </Hint>
      {error && <Notice>{error}</Notice>}
      <form onSubmit={save} className="stack">
        {axes.map((a) => {
          const total = sumOf(a.code);
          const ok = total === amount || total === 0;
          return (
            <section key={a.code} className="split-axis">
              <header>
                <strong>{a.name}</strong>
                <span className={ok ? "muted" : "bad"}>
                  {fmt(total)} / {fmt(amount)}
                </span>
              </header>
              <div className="form grid-3">
                {a.sections.map((sec) => (
                  <Field key={sec.code} label={`${sec.code} · ${sec.name}`}>
                    <input
                      inputMode="decimal"
                      value={cells[a.code]?.[sec.code] ?? ""}
                      onChange={(e) => setCells((prev) => ({
                        ...prev,
                        [a.code]: { ...prev[a.code], [sec.code]: e.target.value },
                      }))}
                    />
                  </Field>
                ))}
              </div>
            </section>
          );
        })}
        <div className="form-actions">
          <Button type="button" onClick={onCancel}>Annuler</Button>
          <Button type="submit" variant="primary" disabled={busy}>{busy ? "Enregistrement…" : "Enregistrer"}</Button>
        </div>
      </form>
    </Dialog>
  );
}
