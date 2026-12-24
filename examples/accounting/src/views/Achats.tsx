import { useEffect, useState, type FormEvent } from "react";
import { addDays, api, CURRENCIES, fmt, parseCents, PAYMENT_MODES, today, type Account, type Contact, type DueItems, type PurchaseInvoice, bookCurrency, symbolOf } from "../api";
import { Button, Card, Dialog, Empty, Field, Notice, Segmented, useLoad, usePagedLoad, notify } from "../ui";
import { useTableRate } from "../rates";

const VAT_RATES = [0, 5.5, 10, 20];

/** Supplier invoices (achats) and the due dates to pay or collect (échéancier). */
export function Achats({ year }: { year: string }) {
  const [tab, setTab] = useState<"factures" | "echeances">("factures");
  return (
    <>
      <Segmented value={tab} onChange={setTab} options={[
        { id: "factures", label: "Factures fournisseurs", icon: "purchases" },
        { id: "echeances", label: "Échéancier", icon: "calendar" },
      ]} />
      {tab === "factures" ? <Purchases year={year} /> : <DueList />}
    </>
  );
}

function Purchases({ year }: { year: string }) {
  const purchases = usePagedLoad((page, size) => api.purchases(year, page, size), [year]);
  const suppliers = useLoad(() => api.contacts(), []);
  const [creating, setCreating] = useState(false);
  const [paying, setPaying] = useState<PurchaseInvoice | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const open = () => setCreating(true);
    window.addEventListener("app:new", open);
    return () => window.removeEventListener("app:new", open);
  }, []);

  return (
    <>
      {creating && (
        <NewPurchase suppliers={(suppliers.data ?? []).filter((c) => c.is_supplier)} year={year}
          onDone={() => { setCreating(false); purchases.reload(); }} onCancel={() => setCreating(false)} />
      )}
      {paying && (
        <PayPurchase purchase={paying} onClose={() => setPaying(null)} onError={setError}
          onDone={() => { setPaying(null); purchases.reload(); }} />
      )}
      <Card title={`Factures fournisseurs ${year}`} icon="purchases">
        {(error || purchases.error) && <Notice>{error ?? purchases.error}</Notice>}
        {purchases.data?.length === 0 && <Empty icon="purchases">Aucune facture fournisseur pour {year}.</Empty>}
        {purchases.data && purchases.data.length > 0 && (
          <table className="table">
            <thead>
              <tr><th>N° fournisseur</th><th>Date</th><th>Fournisseur</th><th>Échéance</th><th>Libellé</th><th className="num">TTC</th><th>Statut</th><th /></tr>
            </thead>
            <tbody>
              {purchases.data.map((p) => (
                <tr key={p.id}>
                  <td className="code">{p.number}</td>
                  <td>{p.date}</td>
                  <td>{p.supplier}</td>
                  <td>{p.due}</td>
                  <td className="muted">{p.label}</td>
                  <td className="num">{fmt(p.total_ttc)}</td>
                  <td><span className={`pill ${p.paid ? "paid" : p.due < today() ? "late" : "open"}`}>
                    {p.paid ? "Réglée" : p.due < today() ? "En retard" : "À payer"}</span></td>
                  <td className="row-actions">
                    {!p.paid && <Button variant="subtle" onClick={() => setPaying(p)}>Régler</Button>}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
        {purchases.pager}
      </Card>
    </>
  );
}

function NewPurchase({ suppliers, year, onDone, onCancel }: {
  suppliers: Contact[]; year: string; onDone: () => void; onCancel: () => void;
}) {
  const accounts = useLoad(() => api.accounts(), []);
  const expenseAccounts = (accounts.data ?? []).filter((a: Account) => a.kind === "expense" || a.kind === "asset");
  const [contactId, setContactId] = useState<number | "">(suppliers[0]?.id ?? "");
  const [number, setNumber] = useState("");
  const [label, setLabel] = useState("");
  const [date, setDate] = useState(year === new Date().getFullYear().toString() ? today() : `${year}-01-01`);
  const [due, setDue] = useState(addDays(date, 30));
  const [account, setAccount] = useState("606");
  const [ht, setHt] = useState("");
  const [vat, setVat] = useState(20);
  const [currency, setCurrency] = useState(bookCurrency());
  const [rateText, setRateText] = useState("1");
  const rateSource = useTableRate(currency, date, setRateText);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setBusy(true);
    try {
      await api.purchaseCreate({
        contact_id: Number(contactId), date, due, number, label, account_code: account,
        ht: parseCents(ht) || 0, vat_rate: Math.round(vat), currency,
        rate: currency === bookCurrency() ? 1 : Number(rateText.replace(",", ".")) || 0,
      });
      notify(`Achat ${number} enregistré.`);
      onDone();
    } catch (err) {
      setError(String(err));
      setBusy(false);
    }
  }

  return (
    <Card title="Nouvelle facture fournisseur" icon="purchases">
      <form className="form" onSubmit={submit}>
        {error && <Notice>{error}</Notice>}
        {suppliers.length === 0 && <Notice>Ajoutez d'abord un fournisseur dans Tiers (cochez « fournisseur »).</Notice>}
        <div className="grid-3">
          <Field label="Fournisseur" help="Le fournisseur qui a émis la facture. Créez-le dans Tiers, avec la case fournisseur cochée.">
            <select value={contactId} onChange={(e) => setContactId(Number(e.target.value))} required>
              {suppliers.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
            </select>
          </Field>
          <Field label="N° de sa facture" help="Le numéro figurant sur la facture du fournisseur. Il sert au rapprochement."><input value={number} onChange={(e) => setNumber(e.target.value)} required /></Field>
          <Field label="Libellé" help="Description courte de l’achat, reprise dans le journal."><input value={label} onChange={(e) => setLabel(e.target.value)} placeholder="ex. Fournitures de bureau" /></Field>
        </div>
        <div className="grid-3">
          <Field label="Date" help="Date de la facture du fournisseur."><input type="date" value={date} onChange={(e) => { setDate(e.target.value); setDue(addDays(e.target.value, 30)); }} required /></Field>
          <Field label="Échéance" help="Date limite de paiement au fournisseur."><input type="date" value={due} onChange={(e) => setDue(e.target.value)} required /></Field>
          <Field label="Compte de charge" help="Compte où l’achat est imputé (ex. 606 fournitures, 615 entretien). Pour un bien durable, préférez une immobilisation.">
            <select value={account} onChange={(e) => setAccount(e.target.value)}>
              {expenseAccounts.map((a) => <option key={a.code} value={a.code}>{a.code} · {a.name}</option>)}
            </select>
          </Field>
        </div>
        <div className="grid-3">
          <Field label={`Montant HT (${currency})`} help="Montant hors taxes, dans la devise de la facture. La TVA est calculée sur ce montant."><input className="num" inputMode="decimal" placeholder="0,00" value={ht} onChange={(e) => setHt(e.target.value)} required /></Field>
          <Field label="TVA" help="Taux de TVA applicable à cet achat. La TVA déductible va au compte 44566.">
            <select value={vat} onChange={(e) => setVat(Number(e.target.value))}>
              {VAT_RATES.map((v) => <option key={v} value={v}>{v} %</option>)}
            </select>
          </Field>
          <Field label="Devise" help="Devise de la facture. Par défaut la devise de la société. Une autre devise demande un taux.">
            <select value={currency} onChange={(e) => { setCurrency(e.target.value); rateSource.reset(); }}>
              {CURRENCIES.map((c) => <option key={c} value={c}>{c}</option>)}
            </select>
          </Field>
        </div>
        {currency !== bookCurrency() && (
          <Field label={`Taux (1 ${currency} en ${symbolOf(bookCurrency())})${rateSource.fromTable ? " · table des taux" : ""}`} help="Valeur, en devise de la société, d’une unité de la devise à la date de la facture. Exemple : 0,92 si 1 USD vaut 0,92 €.">
            <input inputMode="decimal" value={rateText} onChange={(e) => { setRateText(e.target.value); rateSource.typed(); }} required />
          </Field>
        )}
        <footer className="form-actions">
          <Button onClick={onCancel}>Annuler</Button>
          <Button variant="primary" type="submit" disabled={busy || !contactId}>Enregistrer la facture</Button>
        </footer>
      </form>
    </Card>
  );
}

function PayPurchase({ purchase, onClose, onDone, onError }: {
  purchase: PurchaseInvoice; onClose: () => void; onDone: () => void; onError: (m: string) => void;
}) {
  const [date, setDate] = useState(today());
  const [mode, setMode] = useState("virement");
  const [busy, setBusy] = useState(false);

  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    try {
      await api.purchasePay(purchase.id, date, mode);
      notify("Règlement fournisseur enregistré.");
      onDone();
    } catch (err) {
      onError(String(err));
      setBusy(false);
    }
  }

  return (
    <Dialog title={`Régler ${purchase.number}`} onClose={onClose}>
      <form className="form" onSubmit={submit}>
        <div className="grid-2">
          <Field label="Date du règlement" help="Date du paiement au fournisseur. Elle solde la dette au compte 401."><input type="date" value={date} onChange={(e) => setDate(e.target.value)} required /></Field>
          <Field label="Mode de paiement" help="Moyen utilisé pour payer le fournisseur.">
            <select value={mode} onChange={(e) => setMode(e.target.value)}>
              {Object.entries(PAYMENT_MODES).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
            </select>
          </Field>
        </div>
        <footer className="form-actions">
          <Button onClick={onClose}>Annuler</Button>
          <Button variant="primary" type="submit" disabled={busy}>Régler {fmt(purchase.total_ttc)}</Button>
        </footer>
      </form>
    </Dialog>
  );
}

/** What is still to pay (fournisseurs) and to collect (clients), oldest due date first. */
function DueList() {
  const due = useLoad(() => api.dueItems(), []);
  const data: DueItems = due.data ?? { receivable: [], payable: [] };
  const late = (xs: { late: boolean }[]) => xs.filter((x) => x.late).length;
  return (
    <>
      {due.error && <Notice>{due.error}</Notice>}
      <div className="grid-2">
        <Card title={`À encaisser (${data.receivable.length})`} icon="invoice">
          {data.receivable.length === 0 && <Empty icon="invoice">Rien à encaisser.</Empty>}
          {data.receivable.length > 0 && <DueTable rows={data.receivable} />}
          <p className="muted">{late(data.receivable)} en retard</p>
        </Card>
        <Card title={`À payer (${data.payable.length})`} icon="purchases">
          {data.payable.length === 0 && <Empty icon="purchases">Rien à payer.</Empty>}
          {data.payable.length > 0 && <DueTable rows={data.payable} />}
          <p className="muted">{late(data.payable)} en retard</p>
        </Card>
      </div>
    </>
  );
}

function DueTable({ rows }: { rows: { id: number; number: string; third: string; due: string; amount: number; late: boolean }[] }) {
  return (
    <table className="table compact">
      <thead><tr><th>Échéance</th><th>N°</th><th>Tiers</th><th className="num">Montant</th></tr></thead>
      <tbody>
        {rows.map((r) => (
          <tr key={r.id} className={r.late ? "bad" : ""}>
            <td>{r.due}</td><td className="code">{r.number}</td><td>{r.third}</td><td className="num">{fmt(r.amount)}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
