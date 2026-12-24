import { useEffect, useState, type FormEvent } from "react";
import { api, type Contact } from "../api";
import { Button, Card, Empty, Field, Notice, useLoad, usePaging, notify } from "../ui";

const blank = (): Partial<Contact> & { name: string } => ({ name: "", is_customer: true, is_supplier: false, email: "", tax_id: "" });

export function Contacts() {
  const contacts = useLoad(() => api.contacts(), []);
  const pg = usePaging(contacts.data);
  const [form, setForm] = useState<Partial<Contact> & { name: string } | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const open = () => setForm(blank());
    window.addEventListener("app:new", open);
    return () => window.removeEventListener("app:new", open);
  }, []);

  async function save(e: FormEvent) {
    e.preventDefault();
    if (!form) return;
    setError(null);
    try {
      await api.contactSave(form);
      notify("Tiers enregistré.");
      setForm(null);
      contacts.reload();
    } catch (err) {
      setError(String(err));
    }
  }

  return (
    <>
      {form && (
        <Card title={form.id ? "Modifier le tiers" : "Nouveau tiers"} icon="contacts">
          <form className="form" onSubmit={save}>
            {error && <Notice>{error}</Notice>}
            <div className="grid-3">
              <Field label="Nom" help="Nom commercial ou raison sociale, tel qu’il apparaît sur les factures."><input value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} required autoFocus /></Field>
              <Field label="E-mail" help="Adresse pour l’envoi des factures et des relances."><input type="email" value={form.email ?? ""} onChange={(e) => setForm({ ...form, email: e.target.value })} /></Field>
              <Field label="N° TVA / SIRET" help="Numéro de TVA intracommunautaire ou SIRET. Il figure sur les factures aux clients assujettis."><input value={form.tax_id ?? ""} onChange={(e) => setForm({ ...form, tax_id: e.target.value })} /></Field>
            </div>
            <div className="checks">
              <label><input type="checkbox" checked={!!form.is_customer} onChange={(e) => setForm({ ...form, is_customer: e.target.checked })} /> Client</label>
              <label><input type="checkbox" checked={!!form.is_supplier} onChange={(e) => setForm({ ...form, is_supplier: e.target.checked })} /> Fournisseur</label>
            </div>
            <footer className="form-actions">
              <Button onClick={() => setForm(null)}>Annuler</Button>
              <Button variant="primary" type="submit">Enregistrer</Button>
            </footer>
          </form>
        </Card>
      )}
      <Card title="Clients et fournisseurs" icon="contacts">
        {contacts.error && <Notice>{contacts.error}</Notice>}
        {contacts.data?.length === 0 && <Empty icon="contacts">Aucun tiers. Ajoutez un client pour émettre une facture.</Empty>}
        {contacts.data && contacts.data.length > 0 && (
          <table className="table">
            <thead><tr><th>Nom</th><th>Type</th><th>E-mail</th><th>N° TVA / SIRET</th></tr></thead>
            <tbody>
              {pg.rows.map((c) => (
                <tr key={c.id} className="clickable" onClick={() => setForm(c)}>
                  <td>{c.name}</td>
                  <td>{[c.is_customer && "Client", c.is_supplier && "Fournisseur"].filter(Boolean).join(" · ")}</td>
                  <td>{c.email}</td>
                  <td className="code">{c.tax_id}</td>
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
