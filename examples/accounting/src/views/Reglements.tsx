import { api, fmt, PAYMENT_MODES } from "../api";
import { Card, Empty, Notice, Stat, useLoad, usePaging } from "../ui";

/** Every settlement of the year: customer receipts, supplier payments and refunds. */
export function Reglements({ year }: { year: string }) {
  const payments = useLoad(() => api.payments(year), [year]);
  const pg = usePaging(payments.data);
  const all = payments.data ?? [];
  const received = all.filter((p) => p.direction === "in").reduce((t, p) => t + p.amount, 0);
  const paid = all.filter((p) => p.direction === "out").reduce((t, p) => t + p.amount, 0);
  return (
    <>
      {payments.error && <Notice>{payments.error}</Notice>}
      <div className="stats">
        <Stat label="Encaissé" value={fmt(received)} tone="good" icon="money" />
        <Stat label="Décaissé" value={fmt(paid)} tone="bad" icon="cash" />
        <Stat label="Solde des règlements" value={fmt(received - paid)} icon="reports" />
      </div>
      <Card title={`Règlements ${year}`} icon="cash">
        {all.length === 0 && <Empty icon="cash">Aucun règlement pour {year}.</Empty>}
        {all.length > 0 && (
          <table className="table">
            <thead><tr><th>Date</th><th>Sens</th><th>Tiers</th><th>Libellé</th><th>Mode</th><th className="num">Montant</th></tr></thead>
            <tbody>
              {pg.rows.map((p) => (
                <tr key={p.id}>
                  <td>{p.date}</td>
                  <td><span className={`pill ${p.direction === "in" ? "paid" : "late"}`}>{p.direction === "in" ? "Encaissement" : "Décaissement"}</span></td>
                  <td>{p.third}</td>
                  <td className="muted">{p.label}</td>
                  <td>{PAYMENT_MODES[p.mode] ?? p.mode}</td>
                  <td className="num">{fmt(p.direction === "in" ? p.amount : -p.amount)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
        {pg.pager}
      </Card>
    </>
  );
}
