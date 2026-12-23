import { api, fmt, type Forecast } from "../api";
import { Card, Empty, Notice, Stat, useLoad } from "../ui";

const monthLabel = (m: string) =>
  new Date(`${m}-01T00:00:00`).toLocaleDateString("fr-FR", { month: "long", year: "numeric" });

/** Cash planning: bank balance now, expected receipts and payments by month. */
export function Tresorerie() {
  const fc = useLoad<Forecast>(() => api.treasury(), []);
  const due = useLoad(() => api.dueItems(), []);
  const data = fc.data;
  const late = due.data
    ? [...due.data.receivable.filter((r) => r.late), ...due.data.payable.filter((p) => p.late)]
    : [];
  return (
    <>
      {(fc.error || due.error) && <Notice>{fc.error ?? due.error}</Notice>}
      {data && (
        <>
          <div className="stats">
            <Stat label="Solde bancaire" value={fmt(data.balance)} tone={data.balance < 0 ? "bad" : "good"} icon="bank" />
            <Stat label="Encaissements prévus (3 mois)" value={fmt(data.months.reduce((t, m) => t + m.in, 0))} icon="up" />
            <Stat label="Décaissements prévus (3 mois)" value={fmt(data.months.reduce((t, m) => t + m.out, 0))} icon="cash" />
          </div>
          <Card title="Prévision par mois" icon="calendar">
            <table className="table">
              <thead><tr><th>Mois</th><th className="num">Encaissements</th><th className="num">Décaissements</th><th className="num">Solde fin de mois</th></tr></thead>
              <tbody>
                {data.months.map((m) => (
                  <tr key={m.month} className={m.end < 0 ? "bad" : ""}>
                    <td style={{ textTransform: "capitalize" }}>{monthLabel(m.month)}</td>
                    <td className="num">{fmt(m.in)}</td>
                    <td className="num">{fmt(m.out)}</td>
                    <td className="num">{fmt(m.end)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            <p className="muted">
              Au-delà de l'horizon : {fmt(data.later_in)} à encaisser, {fmt(data.later_out)} à payer.
              Les échéances passées sont comptées dans le premier mois.
            </p>
          </Card>
          <Card title={`Échéances en retard (${late.length})`} icon="warning">
            {late.length === 0 && <Empty icon="warning">Aucune échéance en retard.</Empty>}
            {late.length > 0 && (
              <table className="table compact">
                <thead><tr><th>Échéance</th><th>N°</th><th>Tiers</th><th className="num">Montant</th></tr></thead>
                <tbody>
                  {late.map((r) => (
                    <tr key={`${r.number}-${r.due}`} className="bad">
                      <td>{r.due}</td><td className="code">{r.number}</td><td>{r.third}</td><td className="num">{fmt(r.amount)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </Card>
        </>
      )}
    </>
  );
}
