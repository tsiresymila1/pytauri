import { useState } from "react";
import { api, fmt, type Amount, type Kind } from "../api";
import { Icon } from "../Icon";
import { Button, Card, Dialog, Empty, Field, Notice, Stat, useLoad } from "../ui";

const TABS = [
  ["trial", "Balance"],
  ["income", "Compte de résultat"],
  ["balance", "Bilan"],
  ["ledger", "Grand livre"],
  ["aged", "Balance âgée"],
  ["reminders", "Relances"],
  ["vat", "TVA (CA3)"],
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
      {tab === "aged" && <AgedBalance />}
      {tab === "reminders" && <Reminders />}
      {tab === "vat" && <Vat year={year} />}
      {tab === "close" && <YearEnd year={year} />}
    </>
  );
}

function TrialBalance({ year }: { year: string }) {
  const rows = useLoad(() => api.trialBalance(year), [year]);
  const totals = rows.data?.reduce((t, r) => ({ d: t.d + r.debit, c: t.c + r.credit }), { d: 0, c: 0 });
  return (
    <Card title={`Balance ${year}`} icon="reports" actions={<Button onClick={() => api.exportCsv("trial-balance", year)}><Icon name="download" size={16} />Exporter CSV</Button>}>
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
    <Card title={`Compte de résultat ${year}`} icon="reports">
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
      <Card title="Actif" icon="bank">
        <Lines title="Total actif" items={b.assets} total={b.total_assets} />
      </Card>
      <Card title="Passif" icon="bank">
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
    <Card title="Grand livre" icon="book" actions={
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
  const [start, setStart] = useState(`${year}-01-01`);
  const [end, setEnd] = useState(`${year}-12-31`);
  // shown right away for the whole year; "Calculer" changes the period
  const [shown, setShown] = useState<{ start: string; end: string }>({ start: `${year}-01-01`, end: `${year}-12-31` });
  const v = useLoad(() => api.ca3(shown.start, shown.end), [shown.start, shown.end]);
  return (
    <Card title="Déclaration TVA (récapitulatif CA3)" icon="percent">
      <form className="form" onSubmit={(e) => { e.preventDefault(); setShown({ start, end }); }}>
        <div className="grid-3">
          <Field label="Du" help="Premier jour de la période. Pour la TVA, la période est en général le mois."><input type="date" value={start} onChange={(e) => setStart(e.target.value)} required /></Field>
          <Field label="Au" help="Dernier jour de la période."><input type="date" value={end} onChange={(e) => setEnd(e.target.value)} required /></Field>
          <Field label=" "><Button variant="primary" type="submit"><Icon name="percent" size={16} />Calculer</Button></Field>
        </div>
      </form>
      {v.error && <Notice>{v.error}</Notice>}
      {v.data && (
        <>
          <h3 className="subhead">Ventes par taux (factures émises sur la période)</h3>
          {v.data.sales.length === 0 ? <Empty>Aucune facture sur la période.</Empty> : (
            <table className="table compact">
              <thead><tr><th>Taux</th><th className="num">Base HT</th><th className="num">TVA</th></tr></thead>
              <tbody>
                {v.data.sales.map((r) => (
                  <tr key={r.rate}><td>{r.rate} %</td><td className="num">{fmt(r.base)}</td><td className="num">{fmt(r.vat)}</td></tr>
                ))}
              </tbody>
            </table>
          )}
          <div className="stats">
            <Stat label="TVA brute (collectée)" value={fmt(v.data.collected)} icon="up" />
            <Stat label="TVA déductible" value={fmt(v.data.deductible)} icon="download" />
            <Stat label={v.data.due >= 0 ? "TVA à payer" : "Crédit de TVA à reporter"}
              value={fmt(Math.abs(v.data.due))} tone={v.data.due > 0 ? "bad" : "good"} />
          </div>
          {!v.data.consistent && (
            <Notice>Écart entre les factures ({fmt(v.data.collected)}) et le journal ({fmt(v.data.journal_collected)}) sur la période : vérifiez les écritures manuelles sur le compte 44571.</Notice>
          )}
          <p className="muted">Récapitulatif pour remplir la CA3 : ce n'est pas le formulaire officiel, à déposer sur impots.gouv.fr.
            La TVA déductible vient des écritures du compte 44566, sans détail par taux.</p>
        </>
      )}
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
    <Card title={`Clôture ${year}`} icon="lock">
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

function AgedBalance() {
  const [asOf, setAsOf] = useState(new Date().toISOString().slice(0, 10));
  const [shown, setShown] = useState(asOf);
  const rows = useLoad(() => api.aged(shown), [shown]);
  const sum = (i: number) => (rows.data ?? []).reduce((t, r) => t + r.buckets[i], 0);
  return (
    <Card title="Balance âgée clients" icon="calendar">
      <form className="form" onSubmit={(e) => { e.preventDefault(); setShown(asOf); }}>
        <div className="grid-3">
          <Field label="Au" help="Date d’arrêté : la situation est calculée à cette date."><input type="date" value={asOf} onChange={(e) => setAsOf(e.target.value)} required /></Field>
          <Field label=" "><Button variant="primary" type="submit">Calculer</Button></Field>
        </div>
      </form>
      {rows.error && <Notice>{rows.error}</Notice>}
      {rows.data?.length === 0 && <Empty icon="check">Aucune facture impayée à cette date.</Empty>}
      {rows.data && rows.data.length > 0 && (
        <table className="table">
          <thead><tr><th>Client</th><th className="num">Non échu / 0-30 j</th><th className="num">31-60 j</th><th className="num">61-90 j</th><th className="num">Plus de 90 j</th><th className="num">Total</th></tr></thead>
          <tbody>
            {rows.data.map((r) => (
              <tr key={r.contact}><td>{r.contact}</td>
                {r.buckets.map((b, i) => <td key={i} className="num">{b ? fmt(b) : ""}</td>)}
                <td className="num"><strong>{fmt(r.total)}</strong></td></tr>
            ))}
          </tbody>
          <tfoot><tr><td>Total</td>
            {[0, 1, 2, 3].map((i) => <td key={i} className="num">{fmt(sum(i))}</td>)}
            <td className="num">{fmt(sum(0) + sum(1) + sum(2) + sum(3))}</td></tr></tfoot>
        </table>
      )}
    </Card>
  );
}

function Reminders() {
  const [asOf, setAsOf] = useState(new Date().toISOString().slice(0, 10));
  const [shown, setShown] = useState(asOf);
  const rows = useLoad(() => api.reminders(shown), [shown]);
  const [preview, setPreview] = useState<{ contactId: number; name: string; url: string } | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function open(r: { contact_id: number; contact: string }) {
    setError(null);
    try {
      const b64 = await api.reminderPreview(r.contact_id, shown);
      const bytes = Uint8Array.from(atob(b64), (c) => c.charCodeAt(0));
      setPreview({ contactId: r.contact_id, name: r.contact, url: URL.createObjectURL(new Blob([bytes], { type: "application/pdf" })) });
    } catch (e) {
      setError(String(e));
    }
  }
  const close = () => {
    if (preview) URL.revokeObjectURL(preview.url);
    setPreview(null);
  };

  return (
    <Card title="Relances clients" icon="warning">
      <form className="form" onSubmit={(e) => { e.preventDefault(); setShown(asOf); }}>
        <div className="grid-3">
          <Field label="Au" help="Date d’arrêté : la situation est calculée à cette date."><input type="date" value={asOf} onChange={(e) => setAsOf(e.target.value)} required /></Field>
          <Field label=" "><Button variant="primary" type="submit">Calculer</Button></Field>
        </div>
      </form>
      {error && <Notice>{error}</Notice>}
      {rows.data?.length === 0 && <Empty icon="check">Aucune facture échue à cette date.</Empty>}
      {rows.data && rows.data.length > 0 && (
        <table className="table">
          <thead><tr><th>Client</th><th>Factures échues</th><th>Niveau</th><th className="num">Montant dû</th><th /></tr></thead>
          <tbody>
            {rows.data.map((r) => (
              <tr key={r.contact_id}>
                <td>{r.contact}</td>
                <td>{r.invoices.map((i) => `${i.number} (${i.days_late} j)`).join(", ")}</td>
                <td><span className="pill late">{r.level}</span></td>
                <td className="num">{fmt(r.total)}</td>
                <td className="row-actions"><Button variant="subtle" onClick={() => open(r)}><Icon name="eye" size={15} />Lettre</Button></td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      {preview && (
        <Dialog title={`Relance : ${preview.name}`} wide onClose={close}>
          <div className="pdf-frame"><iframe title="Relance" src={preview.url} /></div>
          <footer className="form-actions">
            <Button onClick={async () => { try { await api.reveal(await api.reminderSave(preview.contactId, shown)); } catch (e) { setError(String(e)); } }}>
              <Icon name="download" size={16} />Enregistrer la lettre
            </Button>
            <Button variant="primary" onClick={close}>Fermer</Button>
          </footer>
        </Dialog>
      )}
    </Card>
  );
}
