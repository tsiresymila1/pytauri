import { useState } from "react";
import { api, fmt, type Invoice } from "../api";
import { Button, Card, Empty, Notice, useLoad, usePaging } from "../ui";

/** The credit notes (avoirs) of the year, each with the invoice it cancels. */
export function Avoirs({ year }: { year: string }) {
  const invoices = useLoad(() => api.invoices(year), [year]);
  const [error, setError] = useState<string | null>(null);
  const all = invoices.data ?? [];
  const credits = all.filter((i) => i.kind === "credit");
  const byId = new Map(all.map((i) => [i.id, i]));
  const pg = usePaging(credits);

  async function pdf(inv: Invoice) {
    setError(null);
    try {
      await api.reveal(await api.invoicePdf(inv.id));
    } catch (e) {
      setError(String(e));
    }
  }

  return (
    <Card title={`Avoirs ${year}`} icon="refund">
      {(error || invoices.error) && <Notice>{error ?? invoices.error}</Notice>}
      {credits.length === 0 && (
        <Empty icon="refund">Aucun avoir pour {year}. Émettez-en un depuis la liste des factures (bouton Avoir).</Empty>
      )}
      {credits.length > 0 && (
        <table className="table">
          <thead>
            <tr><th>Numéro</th><th>Date</th><th>Client</th><th>Facture annulée</th><th className="num">HT</th><th className="num">TTC</th><th>Motif</th><th /></tr>
          </thead>
          <tbody>
            {pg.rows.map((inv) => (
              <tr key={inv.id}>
                <td className="code">{inv.number}</td>
                <td>{inv.date}</td>
                <td>{inv.contact}</td>
                <td className="code">{inv.refers_to != null ? byId.get(inv.refers_to)?.number ?? "—" : "—"}</td>
                <td className="num">{fmt(inv.total_ht)}</td>
                <td className="num">{fmt(inv.total_ttc)}</td>
                <td className="muted">{inv.lines[0]?.description ?? ""}</td>
                <td className="row-actions">
                  <Button variant="subtle" onClick={() => pdf(inv)}><span>PDF</span></Button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      {pg.pager}
    </Card>
  );
}
