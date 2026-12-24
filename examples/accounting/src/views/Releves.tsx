import { useState } from "react";
import { api, fmt } from "../api";
import { Button, Card, Empty, Field, Notice, Stat, useLoad, usePaging } from "../ui";

/** The account statement (relevé) of one customer or supplier, with a running balance. */
export function Releves({ year }: { year: string }) {
  const contacts = useLoad(() => api.contacts(), []);
  const [contactId, setContactId] = useState<number | "">("");
  const statement = useLoad(
    () => (contactId === "" ? Promise.resolve(null) : api.statement(Number(contactId), year)),
    [contactId, year],
  );
  const pg = usePaging(statement.data?.rows);
  const st = statement.data;
  const [error, setError] = useState<string | null>(null);

  async function exportCsv() {
    setError(null);
    try {
      await api.reveal(await api.statementCsv(Number(contactId), year));
    } catch (e) {
      setError(String(e));
    }
  }
  return (
    <>
      <Card title={`Relevé de compte ${year}`} icon="statement">
        <Field label="Tiers" wide>
          <select value={contactId} onChange={(e) => setContactId(e.target.value === "" ? "" : Number(e.target.value))}>
            <option value="">Choisir un client ou un fournisseur…</option>
            {(contacts.data ?? []).map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
          </select>
        </Field>
      </Card>
      {(error || statement.error || contacts.error) && <Notice>{error ?? statement.error ?? contacts.error}</Notice>}
      {st && (
        <>
          <div className="stats">
            <Stat label="Solde (débit − crédit)" value={fmt(st.balance)} tone={st.balance < 0 ? "bad" : undefined} icon="statement" />
            <Stat label="Débits" value={fmt(st.rows.reduce((t, r) => t + r.debit, 0))} icon="up" />
            <Stat label="Crédits" value={fmt(st.rows.reduce((t, r) => t + r.credit, 0))} icon="cash" />
          </div>
          <Card title={st.contact} icon="statement" actions={
            <Button variant="subtle" onClick={exportCsv}>Exporter CSV</Button>
          }>
            {st.rows.length === 0 && <Empty icon="statement">Aucun mouvement pour {year}.</Empty>}
            {st.rows.length > 0 && (
              <table className="table">
                <thead><tr><th>Date</th><th>Libellé</th><th className="num">Débit</th><th className="num">Crédit</th><th className="num">Solde</th></tr></thead>
                <tbody>
                  {pg.rows.map((r, i) => (
                    <tr key={`${r.date}-${i}`}>
                      <td>{r.date}</td>
                      <td>{r.label}</td>
                      <td className="num">{r.debit ? fmt(r.debit) : ""}</td>
                      <td className="num">{r.credit ? fmt(r.credit) : ""}</td>
                      <td className="num">{fmt(r.balance)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
            {pg.pager}
          </Card>
        </>
      )}
    </>
  );
}
