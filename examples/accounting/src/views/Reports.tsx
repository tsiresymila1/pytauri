import { useState } from "react";
import { api, fmt, type Amount, type Kind } from "../api";
import { Button, Card, Empty, Field, Notice, Stat, useLoad } from "../ui";

const TABS = [
  ["trial", "Balance"],
  ["income", "Compte de résultat"],
  ["balance", "Bilan"],
  ["ledger", "Grand livre"],
  ["vat", "TVA"],
  ["close", "Clôture"],
] as const;
type Tab = (typeof TABS)[number][0];
const KIND: Record<Kind, string> = { asset: "Actif", liability: "Passif", equity: "Capitaux", revenue: "Produit", expense: "Charge" };

export function Reports({ year }: { year: string }) {
  const [tab, setTab] = useState<Tab>("trial");
  return (
    <>
      <div className="segmented" role="tablist">
        {TABS.map(([k, label]) => (
          <button key={k} role="tab" aria-selected={tab === k} className={tab === k ? "on" : ""} onClick={() => setTab(k)}>{label}</button>
        ))}
      </div>
      {tab === "trial" && <TrialBalance year={year} />}
      {tab === "income" && <Income year={year} />}
      {tab === "balance" && <BalanceSheet year={year} />}
      {tab === "ledger" && <GeneralLedger year={year} />}
      {tab === "vat" && <Vat year={year} />}
      {tab === "close" && <YearEnd year={year} />}
    </>
  );
}

function TrialBalance({ year }: { year: string }) {
  const rows = useLoad(() => api.trialBalance(year), [year]);
  const totals = rows.data?.reduce((t, r) => ({ d: t.d + r.debit, c: t.c + r.credit }), { d: 0, c: 0 });
  return (
    <Card title={`Balance ${year}`} actions={<Button onClick={() => api.exportCsv("trial-balance", year)}>Exporter CSV</Button>}>
      {rows.error && <Notice>{rows.error}</Notice>}
      {rows.data?.length === 0 && <Empty>Aucune écriture pour {year}.</Empty>}
      {rows.data && rows.data.length > 0 && (
        <table className="table">
          <thead><tr><th>Compte</th><th>Nature</th><th className="num">Débit</th><th className="num">Crédit</th></tr></thead>
          <tbody>
            {rows.data.map((r) => (
              <tr key={r.code}><td><span className="code">{r.code}</span> {r.name}</td><td>{KIND[r.kind]}</td>
                <td className="num">{r.debit ? fmt(r.debit) : ""}</td><td className="num">{r.credit ? fmt(r.credit) : ""}</td></tr>
            ))}
          </tbody>
          <tfoot>
            <tr><td colSpan={2}><strong>Total</strong></td>
              <td className="num"><strong>{fmt(totals!.d)}</strong></td><td className="num"><strong>{fmt(totals!.c)}</strong></td></tr>
          </tfoot>
        </table>
      )}
    </Card>
  );
}

function Lines({ title, items, total }: { title: string; items: Amount[]; total: number }) {
  return (
    <>
      <h3 className="subhead">{title}</h3>
      <table className="table compact">
        <tbody>
          {items.map((i) => <tr key={i.code}><td><span className="code">{i.code}</span> {i.name}</td><td className="num">{fmt(i.amount)}</td></tr>)}
          <tr className="sum"><td>{title}</td><td className="num">{fmt(total)}</td></tr>
        </tbody>
      </table>
    </>
  );
}

function Income({ year }: { year: string }) {
  const d = useLoad(() => api.income(year), [year]);
  if (!d.data) return d.error ? <Notice>{d.error}</Notice> : null;
  const r = d.data;
  return (
    <Card title={`Compte de résultat ${year}`}>
      <Lines title="Produits" items={r.revenue} total={r.total_revenue} />
      <Lines title="Charges" items={r.expense} total={r.total_expense} />
      <p className={`result ${r.result >= 0 ? "good" : "bad"}`}>Résultat : {fmt(r.result)}</p>
    </Card>
  );
}

function BalanceSheet({ year }: { year: string }) {
  const d = useLoad(() => api.balance(year), [year]);
  if (!d.data) return d.error ? <Notice>{d.error}</Notice> : null;
  const b = d.data;
  const sum = (xs: Amount[]) => xs.reduce((s, x) => s + x.amount, 0);
  return (
    <div className="grid-2">
      <Card title="Actif">
        <Lines title="Total actif" items={b.assets} total={b.total_assets} />
      </Card>
      <Card title="Passif">
        <Lines title="Capitaux propres" items={b.equity} total={sum(b.equity)} />
        <Lines title="Dettes" items={b.liabilities} total={sum(b.liabilities)} />
        <table className="table compact"><tbody><tr className="sum"><td>Résultat de l'exercice</td><td className="num">{fmt(b.result)}</td></tr>
          <tr className="sum"><td>Total passif</td><td className="num">{fmt(b.total_liabilities_equity)}</td></tr></tbody></table>
        <p className={`result ${b.total_assets === b.total_liabilities_equity ? "good" : "bad"}`}>
          {b.total_assets === b.total_liabilities_equity ? "Bilan équilibré" : "Bilan déséquilibré"}
        </p>
      </Card>
    </div>
  );
}

function GeneralLedger({ year }: { year: string }) {
  const accounts = useLoad(() => api.accounts(), []);
  const [code, setCode] = useState("512");
  const d = useLoad(() => api.ledger(code, year), [code, year]);
  return (
    <Card title="Grand livre" actions={
      <select value={code} onChange={(e) => setCode(e.target.value)} aria-label="Compte">
        {accounts.data?.map((a) => <option key={a.code} value={a.code}>{a.code} · {a.name}</option>)}
      </select>
    }>
      {d.error && <Notice>{d.error}</Notice>}
      {d.data?.rows.length === 0 && <Empty>Aucun mouvement sur ce compte.</Empty>}
      {d.data && d.data.rows.length > 0 && (
        <table className="table">
          <thead><tr><th>Date</th><th>Libellé</th><th className="num">Débit</th><th className="num">Crédit</th><th className="num">Solde</th></tr></thead>
          <tbody>
            {d.data.rows.map((r, i) => (
              <tr key={i}><td>{r.date}</td><td>{r.label}</td>
                <td className="num">{r.debit ? fmt(r.debit) : ""}</td><td className="num">{r.credit ? fmt(r.credit) : ""}</td>
                <td className="num">{fmt(r.balance)}</td></tr>
            ))}
          </tbody>
        </table>
      )}
    </Card>
  );
}

function Vat({ year }: { year: string }) {
  const v = useLoad(() => api.vat(year), [year]);
  if (!v.data) return v.error ? <Notice>{v.error}</Notice> : null;
  const d = v.data;
  return (
    <Card title={`TVA ${year}`} actions={<span className="muted">Montants hors taxes en centimes affichés en euros</span>}>
      <div className="stats">
        <Stat label="TVA collectée" value={fmt(d.collected)} />
        <Stat label="TVA déductible" value={fmt(d.deductible)} />
        <Stat label={d.due >= 0 ? "TVA à payer" : "Crédit de TVA"} value={fmt(Math.abs(d.due))}
          tone={d.due > 0 ? "bad" : "good"} />
      </div>
      <p className="muted">Calcul sur les comptes 44571 et 44566 (écritures de l'exercice). Pas encore de détail par taux.</p>
    </Card>
  );
}

function YearEnd({ year }: { year: string }) {
  const d = useLoad(() => api.dashboard(year), [year]);
  const [confirming, setConfirming] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [done, setDone] = useState<string | null>(null);

  async function close() {
    setError(null);
    setDone(null);
    try {
      const r = await api.closeYear(year);
      setDone(r.entry_id ? `Résultat transféré (écriture n° ${r.entry_id}). Exercice ${year} verrouillé.` : `Exercice ${year} verrouillé.`);
      setConfirming(false);
      d.reload();
    } catch (e) {
      setError(String(e));
    }
  }

  if (!d.data) return d.error ? <Notice>{d.error}</Notice> : null;
  return (
    <Card title={`Clôture ${year}`}>
      {error && <Notice>{error}</Notice>}
      {done && <p className="good">{done}</p>}
      {d.data.closed ? (
        <p>L'exercice {year} est clôturé : aucune écriture ne peut plus y être ajoutée.</p>
      ) : (
        <form className="form" onSubmit={(e) => { e.preventDefault(); if (confirming) close(); else setConfirming(true); }}>
          <Field label="Ce qui se passe">
            <span>Le résultat de {year} passe dans les comptes 120 (bénéfice) ou 129 (perte), puis l'exercice est verrouillé.
              Cette action n'est pas réversible dans l'application.</span>
          </Field>
          <div className="form-actions">
            {confirming && <Button onClick={() => setConfirming(false)}>Annuler</Button>}
            <Button variant="primary" type="submit">{confirming ? `Confirmer la clôture ${year}` : `Clôturer l'exercice ${year}`}</Button>
          </div>
        </form>
      )}
    </Card>
  );
}
