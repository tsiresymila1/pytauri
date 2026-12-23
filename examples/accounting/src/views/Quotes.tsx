import { useEffect, useState, type FormEvent } from "react";
import { addDays, api, fmt, parseCents, today, type Contact, type Product, type Quote } from "../api";
import { Icon } from "../Icon";
import { Button, Card, Dialog, Empty, Field, Notice, ProductPick, useLoad, usePaging } from "../ui";

const STATUS: Record<Quote["status"], string> = {
  draft: "Brouillon", sent: "Envoyé", accepted: "Accepté", refused: "Refusé", invoiced: "Facturé",
};

export function Quotes() {
  const quotes = useLoad(() => api.quotes(), []);
  const pg = usePaging(quotes.data);
  const [creating, setCreating] = useState(false);
  const [invoicing, setInvoicing] = useState<Quote | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const open = () => setCreating(true);
    window.addEventListener("app:new", open);
    return () => window.removeEventListener("app:new", open);
  }, []);

  async function move(q: Quote, status: string) {
    setError(null);
    try { await api.quoteStatus(q.id, status); quotes.reload(); } catch (e) { setError(String(e)); }
  }

  return (
    <>
      {creating && <NewQuote onDone={() => { setCreating(false); quotes.reload(); }} onCancel={() => setCreating(false)} />}
      {invoicing && (
        <Dialog title={`Facturer ${invoicing.number}`} onClose={() => setInvoicing(null)}>
          <Invoicing quote={invoicing} onError={setError} onDone={() => { setInvoicing(null); quotes.reload(); }} />
        </Dialog>
      )}
      <Card title="Devis" icon="invoice">
        {error && <Notice>{error}</Notice>}
        {quotes.data?.length === 0 && <Empty icon="invoice">Aucun devis. Créez-en un avec le bouton en haut.</Empty>}
        {quotes.data && quotes.data.length > 0 && (
          <table className="table">
            <thead><tr><th>Numéro</th><th>Date</th><th>Client</th><th>Valable jusqu'au</th><th className="num">TTC</th><th>Statut</th><th /></tr></thead>
            <tbody>
              {pg.rows.map((q) => (
                <tr key={q.id}>
                  <td className="code">{q.number}</td><td>{q.date}</td><td>{q.contact}</td><td>{q.valid_until}</td>
                  <td className="num">{fmt(q.total_ttc)}</td>
                  <td><span className={`pill ${q.status === "accepted" || q.status === "invoiced" ? "paid" : q.status === "refused" ? "late" : "open"}`}>{STATUS[q.status]}</span></td>
                  <td className="row-actions">
                    {q.status === "draft" && <Button variant="subtle" onClick={() => move(q, "sent")}>Envoyé</Button>}
                    {(q.status === "draft" || q.status === "sent") && <>
                      <Button variant="subtle" onClick={() => move(q, "accepted")}><Icon name="check" size={15} />Accepté</Button>
                      <Button variant="subtle" onClick={() => move(q, "refused")}>Refusé</Button>
                    </>}
                    {q.status === "accepted" && <Button variant="subtle" onClick={() => setInvoicing(q)}><Icon name="invoice" size={15} />Facturer</Button>}
                  </td>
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

function Invoicing({ quote, onDone, onError }: { quote: Quote; onDone: () => void; onError: (m: string) => void }) {
  const [date, setDate] = useState(today());
  const [due, setDue] = useState(addDays(today(), 30));
  return (
    <form className="form" onSubmit={async (e: FormEvent) => {
      e.preventDefault();
      try { await api.quoteToInvoice(quote.id, date, due); onDone(); } catch (err) { onError(String(err)); }
    }}>
      <div className="grid-3">
        <Field label="Date de la facture"><input type="date" value={date} onChange={(e) => setDate(e.target.value)} required /></Field>
        <Field label="Échéance"><input type="date" value={due} onChange={(e) => setDue(e.target.value)} required /></Field>
      </div>
      <p className="muted">Les lignes du devis sont reprises telles quelles ; les écritures sont passées au journal des ventes.</p>
      <footer className="form-actions"><Button variant="primary" type="submit"><Icon name="check" size={16} />Créer la facture</Button></footer>
    </form>
  );
}

function NewQuote({ onDone, onCancel }: { onDone: () => void; onCancel: () => void }) {
  const contacts = useLoad(() => api.contacts(), []);
  const products = useLoad(() => api.products(), []);
  const customers = (contacts.data ?? []).filter((c: Contact) => c.is_customer);
  const [contactId, setContactId] = useState<number | "">("");
  const [date, setDate] = useState(today());
  const [valid, setValid] = useState(addDays(today(), 30));
  const [rows, setRows] = useState([{ description: "", quantity: "1", price: "", vat: 20 }]);
  const [error, setError] = useState<string | null>(null);
  const set = (i: number, patch: Partial<(typeof rows)[number]>) =>
    setRows((rs) => rs.map((r, j) => (j === i ? { ...r, ...patch } : r)));
  return (
    <Card title="Nouveau devis" icon="invoice">
      <form className="form" onSubmit={async (e) => {
        e.preventDefault();
        setError(null);
        try {
          await api.quoteCreate({
            contact_id: Number(contactId), date, valid_until: valid,
            lines: rows.map((r) => ({ description: r.description, quantity: Number(r.quantity) || 0, unit_price: parseCents(r.price) || 0, vat_rate: r.vat })),
          });
          onDone();
        } catch (err) { setError(String(err)); }
      }}>
        {error && <Notice>{error}</Notice>}
        <div className="grid-3">
          <Field label="Client">
            <select value={contactId} onChange={(e) => setContactId(Number(e.target.value))} required>
              <option value="">Choisir…</option>
              {customers.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
            </select>
          </Field>
          <Field label="Date"><input type="date" value={date} onChange={(e) => setDate(e.target.value)} required /></Field>
          <Field label="Valable jusqu'au"><input type="date" value={valid} onChange={(e) => setValid(e.target.value)} required /></Field>
        </div>
        <table className="table">
          <thead><tr><th>Description</th><th className="num">Qté</th><th className="num">Prix HT</th><th>TVA</th></tr></thead>
          <tbody>
            {rows.map((r, i) => (
              <tr key={i}>
                <td><input value={r.description} onChange={(e) => set(i, { description: e.target.value })} required /></td>
                <td><input className="num" value={r.quantity} onChange={(e) => set(i, { quantity: e.target.value })} /></td>
                <td><input className="num" value={r.price} placeholder="0,00" onChange={(e) => set(i, { price: e.target.value })} /></td>
                <td><select value={r.vat} onChange={(e) => set(i, { vat: Number(e.target.value) })} aria-label="TVA">
                  {[0, 5.5, 10, 20].map((v) => <option key={v} value={v}>{v} %</option>)}</select></td>
              </tr>
            ))}
          </tbody>
        </table>
        <footer className="form-actions">
          <div className="card-actions">
            <Button variant="subtle" onClick={() => setRows([...rows, { description: "", quantity: "1", price: "", vat: 20 }])}><Icon name="plus" size={15} />Ligne</Button>
            <ProductPick products={products.data ?? []} onPick={(p: Product) => setRows([...rows, {
              description: p.label, quantity: "1", price: (p.unit_price / 100).toFixed(2), vat: p.vat_rate,
            }])} />
          </div>
          <Button onClick={onCancel}>Annuler</Button>
          <Button variant="primary" type="submit" disabled={!contactId}>Enregistrer le devis</Button>
        </footer>
      </form>
    </Card>
  );
}
