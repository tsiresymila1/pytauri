import { api, fmt } from "../api";
import { Card, Empty, Notice, Stat, useLoad } from "../ui";

export function Dashboard({ year }: { year: string }) {
  const d = useLoad(() => api.dashboard(year), [year]);
  const invoices = useLoad(() => api.invoices(year), [year]);
  const entries = useLoad(() => api.entries(year), [year]);

  if (d.error) return <Notice>{d.error}</Notice>;
  if (!d.data) return null;
  const s = d.data;
  return (
    <>
      <div className="stats">
        <Stat label="Chiffre d'affaires" value={fmt(s.revenue)} icon="up" />
        <Stat label="Charges" value={fmt(s.expense)} icon="money" />
        <Stat label="Résultat" value={fmt(s.result)} tone={s.result >= 0 ? "good" : "bad"} icon="reports" />
        <Stat label="Créances clients" value={fmt(s.receivable)} icon="invoice" />
        <Stat label="Trésorerie" value={fmt(s.cash)} icon="bank" />
        <Stat label="Factures en retard" value={`${s.overdue_invoices} · ${fmt(s.overdue_amount)}`} tone={s.overdue_invoices ? "bad" : undefined} icon="warning" />
      </div>
      <div className="grid-2">
        <Card title="Dernières factures" icon="invoice">
          {invoices.data?.length === 0 && <Empty>Aucune facture.</Empty>}
          <ul className="list">
            {invoices.data?.slice(0, 6).map((i) => (
              <li key={i.id}><span className="code">{i.number}</span><span>{i.contact}</span><span className="num">{fmt(i.total_ttc)}</span></li>
            ))}
          </ul>
        </Card>
        <Card title="Dernières écritures" icon="journal">
          {entries.data?.length === 0 && <Empty>Aucune écriture.</Empty>}
          <ul className="list">
            {entries.data?.slice(0, 6).map((e) => (
              <li key={e.id}><time>{e.date}</time><span>{e.label}</span><span className="num">{fmt(e.lines.reduce((s, l) => s + l.debit, 0))}</span></li>
            ))}
          </ul>
        </Card>
      </div>
    </>
  );
}
