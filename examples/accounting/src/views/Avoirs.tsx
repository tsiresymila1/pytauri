import { useState } from "react";
import { api, fmt, type Invoice } from "../api";
import { Button, Card, Empty, Notice, usePagedLoad } from "../ui";
import { printDocument } from "../printer";

/** The credit notes (avoirs) of the year, each with the invoice it cancels. */
export function Avoirs({ year }: { year: string }) {
  const credits = usePagedLoad((page, size) => api.invoices(year, page, size, "credit"), [year]);
  const [error, setError] = useState<string | null>(null);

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
      {(error || credits.error) && <Notice>{error ?? credits.error}</Notice>}
      {credits.data?.length === 0 && (
        <Empty icon="refund">Aucun avoir pour {year}. Émettez-en un depuis la liste des factures (bouton Avoir).</Empty>
      )}
      {credits.data && credits.data.length > 0 && (
        <table className="table">
          <thead>
            <tr><th>Numéro</th><th>Date</th><th>Client</th><th>Facture annulée</th><th className="num">HT</th><th className="num">TTC</th><th>Motif</th><th /></tr>
          </thead>
          <tbody>
            {credits.data.map((inv) => (
              <tr key={inv.id}>
                <td className="code">{inv.number}</td>
                <td>{inv.date}</td>
                <td>{inv.contact}</td>
                <td className="code">{inv.refers_number ?? "—"}</td>
                <td className="num">{fmt(inv.total_ht)}</td>
                <td className="num">{fmt(inv.total_ttc)}</td>
                <td className="muted">{inv.lines[0]?.description ?? ""}</td>
                <td className="row-actions">
                  <Button variant="subtle" onClick={() => pdf(inv)}><span>PDF</span></Button>
                  <Button variant="subtle" onClick={() => printDocument(() => api.invoicePdf(inv.id)).catch((e) => setError(String(e)))}>Imprimer</Button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      {credits.pager}
    </Card>
  );
}
