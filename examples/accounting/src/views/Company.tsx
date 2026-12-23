import { useEffect, useState, type FormEvent } from "react";
import { api, type Company as CompanyT } from "../api";
import { Button, Card, Field, Notice } from "../ui";

const empty: CompanyT = { name: "", address: "", siret: "", vat_number: "", email: "", iban: "", legal_mention: "" };

export function CompanyForm() {
  const [form, setForm] = useState<CompanyT>(empty);
  const [saved, setSaved] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api.company().then(setForm, (e: unknown) => setError(String(e)));
  }, []);

  async function save(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setSaved(false);
    try {
      setForm(await api.companySave(form));
      setSaved(true);
    } catch (err) {
      setError(String(err));
    }
  }

  const set = (k: keyof CompanyT) => (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) =>
    setForm({ ...form, [k]: e.target.value });

  return (
    <Card title="Identité de la société (imprimée sur les factures)" icon="company">
      <form className="form" onSubmit={save}>
        {error && <Notice>{error}</Notice>}
        {saved && <p className="good">Enregistré.</p>}
        <div className="grid-3">
          <Field label="Nom"><input value={form.name} onChange={set("name")} required /></Field>
          <Field label="SIRET"><input value={form.siret} onChange={set("siret")} /></Field>
          <Field label="N° TVA intracommunautaire"><input value={form.vat_number} onChange={set("vat_number")} /></Field>
          <Field label="E-mail"><input type="email" value={form.email} onChange={set("email")} /></Field>
          <Field label="IBAN"><input value={form.iban} onChange={set("iban")} /></Field>
        </div>
        <Field label="Adresse" wide><textarea rows={2} value={form.address} onChange={set("address")} /></Field>
        <Field label="Mention légale (pied de facture)" wide><textarea rows={2} value={form.legal_mention} onChange={set("legal_mention")} /></Field>
        <div className="form-actions"><Button variant="primary" type="submit">Enregistrer</Button></div>
      </form>
    </Card>
  );
}
