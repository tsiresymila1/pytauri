import { useEffect, useMemo, useState } from "react";
import { api, fmt, parseCents, type Account } from "../api";
import { Button, Card, Empty, Hint, Notice, useLoad, notify } from "../ui";

const MONTHS = ["Jan", "Fév", "Mar", "Avr", "Mai", "Juin", "Juil", "Août", "Sep", "Oct", "Nov", "Déc"];

type ViewProps = { year: string; canWrite: boolean };

/** Monthly budget per revenue and expense account, and the comparison with the actual. */
export function Budget({ year, canWrite }: ViewProps) {
  const y = Number(year);
  const accounts = useLoad(() => api.accounts(), []);
  const grid = useLoad(() => api.budgetGrid(y), [y]);
  const report = useLoad(() => api.budgetVsActual(y), [y]);
  const [cells, setCells] = useState<Record<string, string[]>>({});
  const [changed, setChanged] = useState<Set<string>>(new Set());
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const plAccounts = useMemo(
    () => (accounts.data ?? []).filter((a: Account) => a.kind === "revenue" || a.kind === "expense"),
    [accounts.data],
  );

  // the stored grid (cents) becomes the editable text cells (units)
  useEffect(() => {
    if (!grid.data) return;
    const next: Record<string, string[]> = {};
    for (const [code, months] of Object.entries(grid.data)) {
      next[code] = months.map((c) => (c ? (c / 100).toFixed(2).replace(".", ",") : ""));
    }
    setCells(next);
    setChanged(new Set());
  }, [grid.data]);

  const cellValue = (code: string, m: number) => cells[code]?.[m] ?? "";
  const setCell = (code: string, m: number, value: string) => {
    setCells((prev) => {
      const row = [...(prev[code] ?? Array(12).fill(""))];
      row[m] = value;
      return { ...prev, [code]: row };
    });
    setChanged((prev) => new Set(prev).add(`${code}:${m}`));
  };

  async function save() {
    setError(null);
    setMessage(null);
    const lines: { code: string; month: number; amount: number }[] = [];
    for (const key of changed) {
      const [code, m] = key.split(":");
      const raw = cells[code]?.[Number(m)] ?? "";
      const amount = raw.trim() === "" ? 0 : parseCents(raw);
      if (Number.isNaN(amount)) {
        setError(`Montant invalide pour le compte ${code}, mois ${MONTHS[Number(m)]}.`);
        return;
      }
      lines.push({ code, month: Number(m) + 1, amount });
    }
    if (lines.length === 0) {
      setMessage("Rien à enregistrer.");
      return;
    }
    try {
      const n = await api.budgetSave(y, lines);
      setMessage(`${n} montant(s) enregistré(s).`);
      notify(`Budget ${y} enregistré.`);
      setChanged(new Set());
      grid.reload();
      report.reload();
    } catch (e) {
      setError(String(e));
    }
  }

  // the sum of the months, in cents (parseCents gives cents)
  const total = (code: string) => (cells[code] ?? []).reduce((s, v) => s + (v.trim() ? parseCents(v) || 0 : 0), 0);

  return (
    <>
      <Hint>
        Saisissez le budget mensuel de chaque compte de produits (classe 7) ou de charges (classe 6), en euros.
        Le tableau du bas compare le budget annuel au réel de l'exercice {year}. Un écart positif sur une charge
        signifie un dépassement ; sur un produit, un résultat au-dessus du budget.
      </Hint>
      {error && <Notice>{error}</Notice>}
      <Card title={`Budget ${year}`} icon="calendar" actions={
        canWrite && <Button variant="primary" onClick={save} disabled={changed.size === 0}>Enregistrer</Button>
      }>
        {plAccounts.length === 0 ? (
          <Empty icon="calendar">Aucun compte de produits ou de charges dans le plan comptable.</Empty>
        ) : (
          <div className="table-scroll">
            <table className="table budget-grid">
              <thead>
                <tr>
                  <th scope="col">Compte</th>
                  {MONTHS.map((m) => <th key={m} scope="col" className="num">{m}</th>)}
                  <th scope="col" className="num">Total</th>
                </tr>
              </thead>
              <tbody>
                {plAccounts.map((a) => (
                  <tr key={a.code}>
                    <th scope="row"><span className="code">{a.code}</span> {a.name}</th>
                    {MONTHS.map((_, m) => (
                      <td key={m}>
                        <input
                          className="num"
                          inputMode="decimal"
                          aria-label={`${a.name}, ${MONTHS[m]} ${year}`}
                          value={cellValue(a.code, m)}
                          disabled={!canWrite}
                          onChange={(e) => setCell(a.code, m, e.target.value)}
                        />
                      </td>
                    ))}
                    <td className="num"><strong>{fmt(total(a.code))}</strong></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        {message && <p className="muted" role="status">{message}</p>}
      </Card>
      <Card title="Budget et réel" icon="reports">
        {report.error && <Notice>{report.error}</Notice>}
        {report.data && report.data.rows.length === 0 && (
          <Empty icon="reports">Pas encore de budget ni de mouvement sur ces comptes pour {year}.</Empty>
        )}
        {report.data && report.data.rows.length > 0 && (
          <table className="table">
            <thead>
              <tr>
                <th scope="col">Compte</th>
                <th scope="col" className="num">Budget</th>
                <th scope="col" className="num">Réel</th>
                <th scope="col" className="num">Écart</th>
              </tr>
            </thead>
            <tbody>
              {report.data.rows.map((r) => (
                <tr key={r.code}>
                  <th scope="row"><span className="code">{r.code}</span> {r.name}</th>
                  <td className="num">{fmt(r.budget)}</td>
                  <td className="num">{fmt(r.actual)}</td>
                  <td className={`num ${r.gap > 0 && r.kind === "expense" ? "bad" : ""}`}>{fmt(r.gap)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </Card>
    </>
  );
}
