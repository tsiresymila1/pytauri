import { useEffect, useMemo, useState, type FormEvent } from "react";
import { api, fmt, JOURNALS, parseCents, today, type Account, type Entry } from "../api";
import { Icon } from "../Icon";
import { Button, Card, Empty, Field, Notice, useLoad, usePaging } from "../ui";

type Row = { code: string; debit: string; credit: string };
const blank = (): Row => ({ code: "", debit: "", credit: "" });

export function Journal({ year }: { year: string }) {
  const entries = useLoad(() => api.entries(year), [year]);
  const accounts = useLoad(() => api.accounts(), []);
  const pg = usePaging(entries.data);
  const [creating, setCreating] = useState(false);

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
      <Card title={`Journal ${year}`} icon="journal" actions={
        <>
          <Button onClick={() => api.exportCsv("entries", year)}><Icon name="download" size={16} />Exporter CSV</Button>
        </>
      }>
        {entries.error && <Notice>{entries.error}</Notice>}
        {entries.data?.length === 0 && <Empty icon="journal">Aucune écriture pour {year}.</Empty>}
        <div className="entries">
          {pg.rows.map((e: Entry) => (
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
                      <td>{l.name}</td>
                      <td className="num">{l.debit ? fmt(l.debit) : ""}</td>
                      <td className="num">{l.credit ? fmt(l.credit) : ""}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </article>
          ))}
        </div>
        {pg.pager}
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
      onDone();
    } catch (err) {
      setError(String(err));
    } finally {
      setBusy(false);
    }
  }

  // saisie au clavier : Entrée passe à la case suivante, Ctrl/Cmd+Entrée enregistre
  const onGridKey = (e: React.KeyboardEvent<HTMLFormElement>) => {
    if (e.key !== "Enter") return;
    if (e.metaKey || e.ctrlKey) {
      e.preventDefault();
      (e.currentTarget as HTMLFormElement).requestSubmit();
      return;
    }
    if (e.target instanceof HTMLInputElement || e.target instanceof HTMLSelectElement) {
      const fields = Array.from(e.currentTarget.querySelectorAll<HTMLElement>("tbody input, tbody select"));
      const next = fields[fields.indexOf(e.target) + 1];
      if (next) {
        e.preventDefault();
        next.focus();
      }
    }
  };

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
      <form className="form" onSubmit={submit} onKeyDown={onGridKey}>
        {error && <Notice>{error}</Notice>}
        <div className="grid-3">
          <Field label="Date"><input type="date" value={date} onChange={(e) => setDate(e.target.value)} required /></Field>
          <Field label="Libellé"><input value={label} onChange={(e) => setLabel(e.target.value)} required autoFocus /></Field>
          <Field label="Journal">
            <select value={journal} onChange={(e) => setJournal(e.target.value)}>
              {Object.entries(JOURNALS).map(([code, label]) => <option key={code} value={code}>{code} · {label}</option>)}
            </select>
          </Field>
          <Field label="Référence"><input value={reference} onChange={(e) => setReference(e.target.value)} /></Field>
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
