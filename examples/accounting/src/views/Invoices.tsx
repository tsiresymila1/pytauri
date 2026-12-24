import { useEffect, useMemo, useState, type FormEvent } from "react";
import { addDays, api, CURRENCIES, fmt, fmtIn, parseCents, PAYMENT_MODES, today, type Contact, type Invoice, type Product, bookCurrency, symbolOf } from "../api";
import { Icon } from "../Icon";
import { Button, Card, Dialog, Empty, Field, gridKeys, Notice, ProductPick, useLoad, usePagedLoad, notify } from "../ui";
import { printDocument } from "../printer";
import { useTableRate } from "../rates";

const VAT_RATES = [0, 5.5, 10, 20];
type Row = { description: string; quantity: string; price: string; vat: number };

export function Invoices({ year }: { year: string }) {
  const invoices = usePagedLoad((page, size) => api.invoices(year, page, size), [year]);
  const contacts = useLoad(() => api.contacts(), []);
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
              {invoices.data.map((inv) => (
                <tr key={inv.id}>
                  <td className="code">{inv.number}</td>
                  <td>{inv.date}</td>
                  <td>{inv.contact}</td>
                  <td>{inv.due}</td>
                  <td className="num">{fmt(inv.total_ht)}</td>
                  <td className="num">{fmt(inv.total_ttc)}{inv.currency !== bookCurrency() && <span className="muted"><br />{fmtIn(inv.total_ttc_fx, inv.currency)}</span>}</td>
                  <td>{inv.kind === "credit"
                    ? <span className="pill open">Avoir</span>
                    : <span className={`pill ${inv.credited ? "open" : inv.paid ? "paid" : inv.due < today() ? "late" : "open"}`}>
                        {inv.credited ? "Annulée" : inv.paid ? "Payée" : inv.due < today() ? "En retard" : "À encaisser"}</span>}</td>
                  <td className="row-actions">
                    <Button variant="subtle" onClick={() => setPreview(inv)} aria-label="Aperçu"><Icon name="eye" size={16} />Aperçu</Button>
                    <Button variant="subtle" onClick={() => printDocument(() => api.invoicePdf(inv.id)).catch((e) => setError(String(e)))}><Icon name="pdf" size={16} />Imprimer</Button>
                    {!inv.paid && inv.kind === "invoice" && <Button variant="subtle" onClick={() => setPaying(inv)}><Icon name="check" size={16} />Encaisser</Button>}
                    {!inv.paid && inv.kind === "invoice" && !inv.credited && <Button variant="subtle" onClick={() => setCrediting(inv)}>Avoir</Button>}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
        {invoices.pager}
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
  const [currency, setCurrency] = useState(bookCurrency());
  const [rateText, setRateText] = useState("1");
  const rateSource = useTableRate(currency, date, setRateText);
  const rate = currency === bookCurrency() ? 1 : Number(rateText.replace(",", ".")) || 0;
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
      notify("Facture émise.");
      onDone();
    } catch (err) {
      setError(String(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Card title="Nouvelle facture" icon="invoice">
      <form className="form" onSubmit={submit} onKeyDown={gridKeys}>
        {error && <Notice>{error}</Notice>}
        <div className="grid-3">
          <Field label="Client" help="Le client facturé. Créez-le d’abord dans Tiers si besoin.">
            <select value={contactId} onChange={(e) => setContactId(Number(e.target.value))} required>
              {customers.length === 0 && <option value="">Ajoutez un client d'abord</option>}
              {customers.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
            </select>
          </Field>
          <Field label="Date" help="Date d’émission. Elle fixe la période comptable et la numérotation."><input type="date" value={date} onChange={(e) => { setDate(e.target.value); setDue(addDays(e.target.value, 30)); }} required /></Field>
          <Field label="Échéance" help="Date limite de paiement. Par défaut 30 jours après la date d’émission."><input type="date" value={due} onChange={(e) => setDue(e.target.value)} required /></Field>
        </div>
        <div className="grid-3">
          <Field label="Devise" help="Devise de la facture. Par défaut la devise de la société. Une autre devise demande un taux.">
            <select value={currency} onChange={(e) => { setCurrency(e.target.value); rateSource.reset(); }}>
              {CURRENCIES.map((c) => <option key={c} value={c}>{c}</option>)}
            </select>
          </Field>
          {currency !== bookCurrency() && (
            <Field label={`Taux (1 ${currency} en ${symbolOf(bookCurrency())})${rateSource.fromTable ? " · table des taux" : ""}`} help="Valeur, en devise de la société, d’une unité de la devise à la date de la facture. Exemple : 0,92 si 1 USD vaut 0,92 €.">
              <input inputMode="decimal" value={rateText} onChange={(e) => { setRateText(e.target.value); rateSource.typed(); }} required />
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
          <tfoot>
            <tr><td colSpan={4} className="num muted">Total HT</td><td className="num">{fmtIn(totals.ht, currency)}</td><td /></tr>
            <tr><td colSpan={4} className="num muted">TVA</td><td className="num">{fmtIn(totals.vat, currency)}</td><td /></tr>
            <tr className="sum"><td colSpan={4} className="num">Total TTC</td><td className="num">{fmtIn(totals.ttc, currency)}</td><td /></tr>
            {currency !== bookCurrency() && (
              <tr><td colSpan={4} className="num muted">{`Contre-valeur en ${bookCurrency()}`}</td><td className="num muted">{fmt(Math.round(totals.ttc * rate))}</td><td /></tr>
            )}
          </tfoot>
        </table>
        <div className="totals">
          <div className="card-actions">
            <Button variant="subtle" onClick={() => setRows([...rows, { description: "", quantity: "1", price: "", vat: 20 }])}>+ Ligne</Button>
            <ProductPick products={products.data ?? []} onPick={(p: Product) => setRows([...rows, {
              description: p.label, quantity: "1", price: (p.unit_price / 100).toFixed(2), vat: p.vat_rate,
            }])} />
          </div>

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
        <Button onClick={() => printDocument(() => api.invoicePdf(invoice.id)).catch((e) => onError(String(e)))}><Icon name="pdf" size={16} />Imprimer</Button>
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
  const [partial, setPartial] = useState(false);
  const [rows, setRows] = useState<Row[]>(() => invoice.lines.map((l) => ({
    description: l.description, quantity: String(l.quantity), price: (l.unit_price / 100).toFixed(2), vat: l.vat_rate,
  })));
  const set = (i: number, patch: Partial<Row>) =>
    setRows((rs) => rs.map((r, j) => (j === i ? { ...r, ...patch } : r)));
  return (
    <Dialog title={`Avoir sur ${invoice.number}`} onClose={onClose}>
      <form className="form" onSubmit={async (e: FormEvent) => {
        e.preventDefault();
        try {
          const lines = partial
            ? rows.map((r) => ({ description: r.description, quantity: Number(r.quantity) || 0,
                unit_price: parseCents(r.price) || 0, vat_rate: Math.round(r.vat) }))
            : undefined;
          await api.credit(invoice.id, date, reason, lines);
          onDone();
        } catch (err) { onError(String(err)); }
      }}>
        <div className="segmented" role="tablist">
          <button type="button" role="tab" aria-selected={!partial} className={!partial ? "on" : ""} onClick={() => setPartial(false)}>Totalité</button>
          <button type="button" role="tab" aria-selected={partial} className={partial ? "on" : ""} onClick={() => setPartial(true)}>Partiel</button>
        </div>
        {!partial && <p className="muted">Annule la facture de {fmt(invoice.total_ttc)} en totalité.</p>}
        {partial && (
          <>
            <p className="muted">Lignes à avoir, en {invoice.currency} HT. Le montant ne peut pas dépasser ce qui reste dû.</p>
            <table className="table compact">
              <thead><tr><th>Description</th><th className="num">Qté</th><th className="num">Prix HT</th><th>TVA</th><th /></tr></thead>
              <tbody>
                {rows.map((r, i) => (
                  <tr key={i}>
                    <td><input value={r.description} onChange={(e) => set(i, { description: e.target.value })} required /></td>
                    <td><input className="num" inputMode="numeric" value={r.quantity} onChange={(e) => set(i, { quantity: e.target.value })} /></td>
                    <td><input className="num" inputMode="decimal" value={r.price} onChange={(e) => set(i, { price: e.target.value })} /></td>
                    <td>
                      <select value={r.vat} onChange={(e) => set(i, { vat: Number(e.target.value) })} aria-label="TVA">
                        {[0, 5.5, 10, 20].map((v) => <option key={v} value={v}>{v} %</option>)}
                      </select>
                    </td>
                    <td>{rows.length > 1 && <Button variant="subtle" onClick={() => setRows(rows.filter((_, j) => j !== i))} aria-label="Retirer la ligne">×</Button>}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </>
        )}
        <Field label="Date de l'avoir" help="Date de l’avoir. Il annule ou réduit la facture d’origine."><input type="date" value={date} onChange={(e) => setDate(e.target.value)} required /></Field>
        <Field label="Motif" help="Raison de l’avoir, affichée sur le document (ex. retour de marchandise)."><input value={reason} onChange={(e) => setReason(e.target.value)} /></Field>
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
      notify(`Encaissement de la facture ${invoice.number} enregistré.`);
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
          <Field label="Date d'encaissement" help="Date à laquelle le client a payé. Elle alimente la trésorerie et le rapprochement bancaire."><input type="date" value={date} onChange={(e) => setDate(e.target.value)} required /></Field>
          <Field label="Mode de paiement" help="Moyen utilisé (virement, chèque, espèces…). Il est gardé pour les relevés.">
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
