import { useEffect, useMemo, useState, type FormEvent } from "react";
import { addDays, api, fmt, parseCents, today, type Contact, type Invoice } from "../api";
import { Button, Card, Empty, Field, Notice, useLoad } from "../ui";

const VAT_RATES = [0, 5.5, 10, 20];
type Row = { description: string; quantity: string; price: string; vat: number };

export function Invoices({ year }: { year: string }) {
  const invoices = useLoad(() => api.invoices(year), [year]);
  const contacts = useLoad(() => api.contacts(), []);
  const [creating, setCreating] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const open = () => setCreating(true);
    window.addEventListener("app:new", open);
    return () => window.removeEventListener("app:new", open);
  }, []);

  async function pay(inv: Invoice) {
    setError(null);
    try {
      await api.invoicePay(inv.id, today());
      invoices.reload();
    } catch (e) {
      setError(String(e));
    }
  }

  return (
    <>
      {creating && (
        <NewInvoice customers={(contacts.data ?? []).filter((c) => c.is_customer)} year={year}
          onDone={() => { setCreating(false); invoices.reload(); }} onCancel={() => setCreating(false)} />
      )}
      <Card title={`Factures ${year}`} actions={
        <>
          <Button onClick={() => api.exportCsv("trial-balance", year)}>Exporter CSV</Button>
          {!creating && <Button variant="primary" onClick={() => setCreating(true)}>Nouvelle facture</Button>}
        </>
      }>
        {(error || invoices.error) && <Notice>{error ?? invoices.error}</Notice>}
        {invoices.data?.length === 0 && <Empty>Aucune facture pour {year}.</Empty>}
        {invoices.data && invoices.data.length > 0 && (
          <table className="table">
            <thead>
              <tr><th>Numéro</th><th>Date</th><th>Client</th><th>Échéance</th><th className="num">HT</th><th className="num">TTC</th><th>Statut</th><th /></tr>
            </thead>
            <tbody>
              {invoices.data.map((inv) => (
                <tr key={inv.id}>
                  <td className="code">{inv.number}</td>
                  <td>{inv.date}</td>
                  <td>{inv.contact}</td>
                  <td>{inv.due}</td>
                  <td className="num">{fmt(inv.total_ht)}</td>
                  <td className="num">{fmt(inv.total_ttc)}</td>
                  <td><span className={`pill ${inv.paid ? "paid" : inv.due < today() ? "late" : "open"}`}>
                    {inv.paid ? "Payée" : inv.due < today() ? "En retard" : "À encaisser"}</span></td>
                  <td>{!inv.paid && <Button variant="subtle" onClick={() => pay(inv)}>Encaisser</Button>}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </Card>
    </>
  );
}

function NewInvoice({ customers, year, onDone, onCancel }: {
  customers: Contact[]; year: string; onDone: () => void; onCancel: () => void;
}) {
  const [contactId, setContactId] = useState<number | "">(customers[0]?.id ?? "");
  const [date, setDate] = useState(year === new Date().getFullYear().toString() ? today() : `${year}-01-01`);
  const [due, setDue] = useState(addDays(date, 30));
  const [rows, setRows] = useState<Row[]>([{ description: "", quantity: "1", price: "", vat: 20 }]);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const totals = useMemo(() => {
    let ht = 0, vat = 0;
    for (const r of rows) {
      const amount = Math.round((Number(r.quantity) || 0) * (parseCents(r.price) || 0));
      ht += amount;
      vat += Math.round((amount * r.vat) / 100);
    }
    return { ht, vat, ttc: ht + vat };
  }, [rows]);

  const set = (i: number, patch: Partial<Row>) =>
    setRows((rs) => rs.map((r, j) => (j === i ? { ...r, ...patch } : r)));

  async function submit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setBusy(true);
    try {
      await api.invoiceIssue({
        contact_id: Number(contactId), date, due,
        lines: rows.map((r) => ({
          description: r.description, quantity: Number(r.quantity) || 0,
          unit_price: parseCents(r.price) || 0, vat_rate: Math.round(r.vat),
        })),
      });
      onDone();
    } catch (err) {
      setError(String(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Card title="Nouvelle facture">
      <form className="form" onSubmit={submit}>
        {error && <Notice>{error}</Notice>}
        <div className="grid-3">
          <Field label="Client">
            <select value={contactId} onChange={(e) => setContactId(Number(e.target.value))} required>
              {customers.length === 0 && <option value="">Ajoutez un client d'abord</option>}
              {customers.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
            </select>
          </Field>
          <Field label="Date"><input type="date" value={date} onChange={(e) => { setDate(e.target.value); setDue(addDays(e.target.value, 30)); }} required /></Field>
          <Field label="Échéance"><input type="date" value={due} onChange={(e) => setDue(e.target.value)} required /></Field>
        </div>
        <table className="table">
          <thead><tr><th>Description</th><th className="num">Qté</th><th className="num">Prix HT</th><th>TVA</th><th className="num">Total HT</th><th /></tr></thead>
          <tbody>
            {rows.map((r, i) => (
              <tr key={i}>
                <td><input value={r.description} onChange={(e) => set(i, { description: e.target.value })} required /></td>
                <td><input className="num" inputMode="numeric" value={r.quantity} onChange={(e) => set(i, { quantity: e.target.value })} /></td>
                <td><input className="num" inputMode="decimal" placeholder="0,00" value={r.price} onChange={(e) => set(i, { price: e.target.value })} /></td>
                <td>
                  <select value={r.vat} onChange={(e) => set(i, { vat: Number(e.target.value) })} aria-label="TVA">
                    {VAT_RATES.map((v) => <option key={v} value={v}>{v} %</option>)}
                  </select>
                </td>
                <td className="num">{fmt(Math.round((Number(r.quantity) || 0) * (parseCents(r.price) || 0)))}</td>
                <td>{rows.length > 1 && <Button variant="subtle" onClick={() => setRows(rows.filter((_, j) => j !== i))} aria-label="Supprimer la ligne">×</Button>}</td>
              </tr>
            ))}
          </tbody>
        </table>
        <div className="totals">
          <Button variant="subtle" onClick={() => setRows([...rows, { description: "", quantity: "1", price: "", vat: 20 }])}>+ Ligne</Button>
          <dl>
            <dt>Total HT</dt><dd>{fmt(totals.ht)}</dd>
            <dt>TVA</dt><dd>{fmt(totals.vat)}</dd>
            <dt><strong>Total TTC</strong></dt><dd><strong>{fmt(totals.ttc)}</strong></dd>
          </dl>
        </div>
        <footer className="form-actions">
          <Button onClick={onCancel}>Annuler</Button>
          <Button variant="primary" type="submit" disabled={busy || !contactId}>Émettre la facture</Button>
        </footer>
      </form>
    </Card>
  );
}
