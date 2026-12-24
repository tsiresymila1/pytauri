import { api, fmt, PAYMENT_MODES } from "../api";
import { useState } from "react";
import { Button, Card, Empty, MonthlyBars, Notice, Stat, useLoad } from "../ui";
import { Icon } from "../Icon";

const MONTHS = ["jan", "fév", "mar", "avr", "mai", "juin", "juil", "août", "sep", "oct", "nov", "déc"];

const GUIDE_KEY = "accounting.guide.hidden";
const STEPS: { screen: string; label: string; text: string }[] = [
  { screen: "settings", label: "Paramètres", text: "Choisissez le pays, la devise de la société et les modules utilisés." },
  { screen: "accounts", label: "Plan comptable", text: "Vérifiez les comptes ; ajoutez ceux dont votre activité a besoin." },
  { screen: "contacts", label: "Tiers", text: "Créez vos clients et vos fournisseurs." },
  { screen: "invoices", label: "Factures", text: "Émettez votre première facture, puis encaissez-la." },
  { screen: "reports", label: "Rapports & TVA", text: "Consultez le bilan, le compte de résultat et la TVA." },
];

/** First steps for a new company file. Hidden for good once the user closes it. */
function Guide() {
  const [hidden, setHidden] = useState(() => localStorage.getItem(GUIDE_KEY) === "1");
  if (hidden) return null;
  const close = () => {
    localStorage.setItem(GUIDE_KEY, "1");
    setHidden(true);
  };
  return (
    <Card title="Premiers pas" icon="book" actions={<Button onClick={close} aria-label="Masquer le guide"><Icon name="close" size={14} />Masquer</Button>}>
      <ol className="guide">
        {STEPS.map((step, i) => (
          <li key={step.screen}>
            <span className="guide-num">{i + 1}</span>
            <div>
              <button type="button" className="guide-link" onClick={() => window.dispatchEvent(new CustomEvent("app:goto", { detail: step.screen }))}>
                {step.label}
              </button>
              <p className="muted">{step.text}</p>
            </div>
          </li>
        ))}
      </ol>
    </Card>
  );
}

export function Dashboard({ year }: { year: string }) {
  const d = useLoad(() => api.dashboard(year), [year]);
  const monthly = useLoad(() => api.dashboardMonthly(year), [year]);
  const invoices = useLoad(() => api.invoices(year, 0, 6).then((p) => p.rows), [year]);
  const entries = useLoad(() => api.entries(year, 0, 6).then((p) => p.rows), [year]);
  const payments = useLoad(() => api.payments(year, 0, 6).then((p) => p.rows), [year]);
  const treasury = useLoad(() => api.treasury(), []);
  const due = useLoad(() => api.dueItems(), []);

  if (d.error) return <Notice>{d.error}</Notice>;
  if (!d.data) return null;
  const s = d.data;
  const late = (due.data?.receivable ?? []).filter((r) => r.late).slice(0, 6);
  const toPay = (due.data?.payable ?? []).slice(0, 6);
  const next = treasury.data?.months ?? [];
  return (
    <>
      <Guide />
      <div className="stats">
        <Stat label="Chiffre d'affaires" value={fmt(s.revenue)} icon="up" />
        <Stat label="Charges" value={fmt(s.expense)} icon="money" />
        <Stat label="Résultat" value={fmt(s.result)} tone={s.result >= 0 ? "good" : "bad"} icon="reports" />
        <Stat label="Créances clients" value={fmt(s.receivable)} icon="invoice" />
        <Stat label="Trésorerie" value={fmt(s.cash)} icon="bank" />
        <Stat label="Factures en retard" value={`${s.overdue_invoices} · ${fmt(s.overdue_amount)}`} tone={s.overdue_invoices ? "bad" : undefined} icon="warning" />
      </div>
      <Card title={`Recettes et charges ${year}`} icon="reports">
        {monthly.data && (
          <MonthlyBars data={monthly.data.map((m) => ({ label: MONTHS[Number(m.month.slice(5)) - 1], a: m.revenue, b: m.expense }))} />
        )}
        <p className="muted">
          <span className="tag">■ recettes</span> <span className="tag">■ charges</span>
        </p>
      </Card>
      <div className="grid-2">
        <Card title="Trésorerie prévue" icon="money">
          {treasury.error && <Notice>{treasury.error}</Notice>}
          {treasury.data && (
            <>
              <p><span className="muted">Solde bancaire</span> <strong className="num">{fmt(treasury.data.balance)}</strong></p>
              <ul className="list">
                {next.map((m) => (
                  <li key={m.month}>
                    <span>{m.month}</span>
                    <span className="muted">+{fmt(m.in)} / −{fmt(m.out)}</span>
                    <span className={`num ${m.end < 0 ? "bad" : ""}`}>{fmt(m.end)}</span>
                  </li>
                ))}
              </ul>
            </>
          )}
        </Card>
        <Card title={`Créances en retard (${late.length})`} icon="warning">
          {late.length === 0 && <Empty icon="warning">Aucune créance en retard.</Empty>}
          <ul className="list">
            {late.map((r) => (
              <li key={r.id}><span className="code">{r.number}</span><span>{r.third}</span><span className="num bad">{fmt(r.amount)}</span></li>
            ))}
          </ul>
        </Card>
        <Card title="Factures fournisseurs à payer" icon="purchases">
          {toPay.length === 0 && <Empty icon="purchases">Rien à payer.</Empty>}
          <ul className="list">
            {toPay.map((r) => (
              <li key={r.id}><time>{r.due}</time><span>{r.third}</span><span className={`num ${r.late ? "bad" : ""}`}>{fmt(r.amount)}</span></li>
            ))}
          </ul>
        </Card>
        <Card title="Derniers règlements" icon="cash">
          {payments.data?.length === 0 && <Empty icon="cash">Aucun règlement.</Empty>}
          <ul className="list">
            {payments.data?.map((p) => (
              <li key={p.id}>
                <time>{p.date}</time>
                <span>{p.third} · {PAYMENT_MODES[p.mode] ?? p.mode}</span>
                <span className={`num ${p.direction === "in" ? "good" : "bad"}`}>{p.direction === "in" ? "+" : "−"}{fmt(p.amount)}</span>
              </li>
            ))}
          </ul>
        </Card>
        <Card title="Dernières factures" icon="invoice">
          {invoices.data?.length === 0 && <Empty>Aucune facture.</Empty>}
          <ul className="list">
            {invoices.data?.map((i) => (
              <li key={i.id}><span className="code">{i.number}</span><span>{i.contact}</span><span className="num">{fmt(i.total_ttc)}</span></li>
            ))}
          </ul>
        </Card>
        <Card title="Dernières écritures" icon="journal">
          {entries.data?.length === 0 && <Empty>Aucune écriture.</Empty>}
          <ul className="list">
            {entries.data?.map((e) => (
              <li key={e.id}><time>{e.date}</time><span>{e.label}</span><span className="num">{fmt(e.lines.reduce((t, l) => t + l.debit, 0))}</span></li>
            ))}
          </ul>
        </Card>
      </div>
    </>
  );
}
