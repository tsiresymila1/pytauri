import { useEffect, useMemo, useState, type FormEvent } from "react";
import { addDays, api, CURRENCIES, fmt, fmtIn, parseCents, PAYMENT_MODES, today, type Contact, type Invoice, type Product } from "../api";
import { Icon } from "../Icon";
import { Button, Card, Dialog, Empty, Field, Notice, ProductPick, useLoad, usePaging } from "../ui";

const VAT_RATES = [0, 5.5, 10, 20];
type Row = { description: string; quantity: string; price: string; vat: number };

export function Invoices({ year }: { year: string }) {
  const invoices = useLoad(() => api.invoices(year), [year]);
  const contacts = useLoad(() => api.contacts(), []);
  const pg = usePaging(invoices.data);
  const [creating, setCreating] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [preview, setPreview] = useState<Invoice | null>(null);
  const [crediting, setCrediting] = useState<Invoice | null>(null);
  const [paying, setPaying] = useState<Invoice | null>(null);

  useEffect(() => {
    const open = () => setCreating(true);
    window.addEventListener("app:new", open);
    return () => window.removeEventListener("app:new", open);
  }, []);

  return (
    <>
      {paying && (
        <PayDialog invoice={paying} onClose={() => setPaying(null)} onError={setError}
          onDone={() => { setPaying(null); invoices.reload(); }} />
      )}
      {crediting && (
        <CreditDialog invoice={crediting} onClose={() => setCrediting(null)} onError={setError}
          onDone={() => { setCrediting(null); invoices.reload(); }} />
      )}
      {preview && <PreviewDialog invoice={preview} onClose={() => setPreview(null)} onError={setError} />}
      {creating && (
        <NewInvoice customers={(contacts.data ?? []).filter((c) => c.is_customer)} year={year}
          onDone={() => { setCreating(false); invoices.reload(); }} onCancel={() => setCreating(false)} />
      )}
      <Card title={`Factures ${year}`} icon="invoice" actions={
        <>
        </>
      }>
        {(error || invoices.error) && <Notice>{error ?? invoices.error}</Notice>}
        {invoices.data?.length === 0 && <Empty icon="invoice">Aucune facture pour {year}. Créez la première avec le bouton en haut.</Empty>}
        {invoices.data && invoices.data.length > 0 && (
          <table className="table">
            <thead>
              <tr><th>Numéro</th><th>Date</th><th>Client</th><th>Échéance</th><th className="num">HT</th><th className="num">TTC</th><th>Statut</th><th /></tr>
            </thead>
            <tbody>
              {pg.rows.map((inv) => (
                <tr key={inv.id}>
                  <td className="code">{inv.number}</td>
                  <td>{inv.date}</td>
                  <td>{inv.contact}</td>
                  <td>{inv.due}</td>
                  <td className="num">{fmt(inv.total_ht)}</td>
                  <td className="num">{fmt(inv.total_ttc)}{inv.currency !== "EUR" && <span className="muted"><br />{fmtIn(inv.total_ttc_fx, inv.currency)}</span>}</td>
                  <td>{inv.kind === "credit"
                    ? <span className="pill open">Avoir</span>
                    : <span className={`pill ${inv.credited ? "open" : inv.paid ? "paid" : inv.due < today() ? "late" : "open"}`}>
                        {inv.credited ? "Annulée" : inv.paid ? "Payée" : inv.due < today() ? "En retard" : "À encaisser"}</span>}</td>
                  <td className="row-actions">
                    <Button variant="subtle" onClick={() => setPreview(inv)} aria-label="Aperçu"><Icon name="eye" size={16} />Aperçu</Button>
                    {!inv.paid && inv.kind === "invoice" && <Button variant="subtle" onClick={() => setPaying(inv)}><Icon name="check" size={16} />Encaisser</Button>}
                    {!inv.paid && inv.kind === "invoice" && !inv.credited && <Button variant="subtle" onClick={() => setCrediting(inv)}>Avoir</Button>}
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

function NewInvoice({ customers, year, onDone, onCancel }: {
  customers: Contact[]; year: string; onDone: () => void; onCancel: () => void;
}) {
  const [contactId, setContactId] = useState<number | "">(customers[0]?.id ?? "");
  const [date, setDate] = useState(year === new Date().getFullYear().toString() ? today() : `${year}-01-01`);
  const [due, setDue] = useState(addDays(date, 30));
  const [rows, setRows] = useState<Row[]>([{ description: "", quantity: "1", price: "", vat: 20 }]);
  const [currency, setCurrency] = useState("EUR");
  const [rateText, setRateText] = useState("1");
  const rate = currency === "EUR" ? 1 : Number(rateText.replace(",", ".")) || 0;
  const products = useLoad(() => api.products(), []);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  // totals in the invoice currency; the EUR booking follows at the rate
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
        contact_id: Number(contactId), date, due, currency, rate,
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
    <Card title="Nouvelle facture" icon="invoice">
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
        <div className="grid-3">
          <Field label="Devise">
            <select value={currency} onChange={(e) => setCurrency(e.target.value)}>
              {CURRENCIES.map((c) => <option key={c} value={c}>{c}</option>)}
            </select>
          </Field>
          {currency !== "EUR" && (
            <Field label={`Taux (1 ${currency} en €)`}>
              <input inputMode="decimal" value={rateText} onChange={(e) => setRateText(e.target.value)} required />
            </Field>
          )}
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
                <td className="num">{fmtIn(Math.round((Number(r.quantity) || 0) * (parseCents(r.price) || 0)), currency)}</td>
                <td>{rows.length > 1 && <Button variant="subtle" onClick={() => setRows(rows.filter((_, j) => j !== i))} aria-label="Supprimer la ligne">×</Button>}</td>
              </tr>
            ))}
          </tbody>
        </table>
        <div className="totals">
          <div className="card-actions">
            <Button variant="subtle" onClick={() => setRows([...rows, { description: "", quantity: "1", price: "", vat: 20 }])}>+ Ligne</Button>
            <ProductPick products={products.data ?? []} onPick={(p: Product) => setRows([...rows, {
              description: p.label, quantity: "1", price: (p.unit_price / 100).toFixed(2), vat: p.vat_rate,
            }])} />
          </div>
          <dl>
            <dt>Total HT</dt><dd>{fmtIn(totals.ht, currency)}</dd>
            <dt>TVA</dt><dd>{fmtIn(totals.vat, currency)}</dd>
            <dt><strong>Total TTC</strong></dt><dd><strong>{fmtIn(totals.ttc, currency)}</strong></dd>
            {currency !== "EUR" && <><dt className="muted">Contre-valeur</dt><dd className="muted">{fmt(Math.round(totals.ttc * rate))}</dd></>}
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

/** The invoice PDF in a sheet: rendered by Python, shown by the webview's PDF view. */
function PreviewDialog({ invoice, onClose, onError }: { invoice: Invoice; onClose: () => void; onError: (m: string) => void }) {
  const [url, setUrl] = useState<string | null>(null);
  useEffect(() => {
    let created: string | null = null;
    api.invoicePreview(invoice.id).then((b64) => {
      const bytes = Uint8Array.from(atob(b64), (c) => c.charCodeAt(0));
      created = URL.createObjectURL(new Blob([bytes], { type: "application/pdf" }));
      setUrl(created);
    }, (e: unknown) => onError(String(e)));
    return () => { if (created) URL.revokeObjectURL(created); };
  }, [invoice.id, onError]);

  async function save() {
    try {
      await api.reveal(await api.invoicePdf(invoice.id));
    } catch (e) {
      onError(String(e));
    }
  }

  return (
    <Dialog title={`Facture ${invoice.number}`} wide onClose={onClose}>
      <div className="pdf-frame">
        {url ? <iframe title={`Facture ${invoice.number}`} src={url} /> : <p className="muted">Génération du PDF…</p>}
      </div>
      <footer className="form-actions">
        <Button onClick={save}><Icon name="download" size={16} />Enregistrer le PDF</Button>
        <Button variant="primary" onClick={onClose}>Fermer</Button>
      </footer>
    </Dialog>
  );
}

/** An avoir cancels the invoice in full: the revenue and the VAT are reversed. */
function CreditDialog({ invoice, onClose, onDone, onError }: {
  invoice: Invoice; onClose: () => void; onDone: () => void; onError: (m: string) => void;
}) {
  const [date, setDate] = useState(today());
  const [reason, setReason] = useState("");
  return (
    <Dialog title={`Avoir sur ${invoice.number}`} onClose={onClose}>
      <form className="form" onSubmit={async (e: FormEvent) => {
        e.preventDefault();
        try { await api.credit(invoice.id, date, reason); onDone(); } catch (err) { onError(String(err)); }
      }}>
        <p className="muted">Annule la facture de {fmt(invoice.total_ttc)} en totalité.</p>
        <Field label="Date de l'avoir"><input type="date" value={date} onChange={(e) => setDate(e.target.value)} required /></Field>
        <Field label="Motif"><input value={reason} onChange={(e) => setReason(e.target.value)} /></Field>
        <footer className="form-actions">
          <Button onClick={onClose}>Annuler</Button>
          <Button variant="primary" type="submit">Émettre l'avoir</Button>
        </footer>
      </form>
    </Dialog>
  );
}

/** Settle an invoice: the date and the payment mode (virement, carte, chèque…). */
function PayDialog({ invoice, onClose, onDone, onError }: {
  invoice: Invoice; onClose: () => void; onDone: () => void; onError: (m: string) => void;
}) {
  const [date, setDate] = useState(today());
  const [mode, setMode] = useState("virement");
  const [busy, setBusy] = useState(false);

  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    try {
      await api.invoicePay(invoice.id, date, mode);
      onDone();
    } catch (err) {
      onError(String(err));
      setBusy(false);
    }
  }

  return (
    <Dialog title={`Encaisser ${invoice.number}`} onClose={onClose}>
      <form className="form" onSubmit={submit}>
        <div className="grid-2">
          <Field label="Date d'encaissement"><input type="date" value={date} onChange={(e) => setDate(e.target.value)} required /></Field>
          <Field label="Mode de paiement">
            <select value={mode} onChange={(e) => setMode(e.target.value)}>
              {Object.entries(PAYMENT_MODES).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
            </select>
          </Field>
        </div>
        <footer className="form-actions">
          <Button onClick={onClose}>Annuler</Button>
          <Button variant="primary" type="submit" disabled={busy}>Encaisser {fmt(invoice.total_ttc)}</Button>
        </footer>
      </form>
    </Dialog>
  );
}
