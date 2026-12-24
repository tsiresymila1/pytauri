import { useEffect, useState, type FormEvent } from "react";
import { api, type Company as CompanyT } from "../api";
import { readDataUrl } from "../files";
import { Button, Card, Field, Notice } from "../ui";

const empty: CompanyT = { name: "", address: "", siret: "", vat_number: "", email: "", iban: "", legal_mention: "", logo: "" };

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

  async function pickLogo(file: File | undefined) {
    if (!file) return;
    setError(null);
    try {
      const url = await readDataUrl(file);
      await api.companyLogoSave(url);
      setForm({ ...form, logo: url });
      setSaved(true);
    } catch (err) {
      setError(String(err));
    }
  }

  async function removeLogo() {
    setError(null);
    try {
      await api.companyLogoRemove();
      setForm({ ...form, logo: "" });
    } catch (err) {
      setError(String(err));
    }
  }

  return (
    <Card title="Identité de la société (imprimée sur les factures)" icon="company">
      <form className="form" onSubmit={save}>
        {error && <Notice>{error}</Notice>}
        {saved && <p className="good">Enregistré.</p>}
        <div className="logo-row">
          {form.logo ? <img className="logo-preview" src={form.logo} alt="Logo de la société" /> : <span className="logo-empty muted">Pas de logo</span>}
          <label className="btn">
            Choisir un logo (PNG ou JPEG)
            <input type="file" accept="image/png,image/jpeg" hidden onChange={(e) => pickLogo(e.target.files?.[0])} />
          </label>
          {form.logo && <Button variant="subtle" onClick={removeLogo}>Retirer</Button>}
        </div>
        <div className="grid-3">
          <Field label="Nom" help="Raison sociale, affichée en tête des factures."><input value={form.name} onChange={set("name")} required /></Field>
          <Field label="SIRET" help="Numéro SIRET à 14 chiffres, obligatoire sur les factures françaises."><input value={form.siret} onChange={set("siret")} /></Field>
          <Field label="N° TVA intracommunautaire" help="Numéro de TVA intracommunautaire (FR suivi de 11 caractères). Figure sur les factures."><input value={form.vat_number} onChange={set("vat_number")} /></Field>
          <Field label="E-mail" help="Adresse de contact, affichée sur les documents."><input type="email" value={form.email} onChange={set("email")} /></Field>
          <Field label="IBAN" help="Coordonnées bancaires pour le règlement par virement."><input value={form.iban} onChange={set("iban")} /></Field>
        </div>
        <Field label="Adresse" help="Adresse du siège, affichée sur les factures." wide><textarea rows={2} value={form.address} onChange={set("address")} /></Field>
        <Field label="Mention légale (pied de facture)" help="Texte en bas de facture. Par défaut, l’indemnité forfaitaire pour retard de paiement." wide><textarea rows={2} value={form.legal_mention} onChange={set("legal_mention")} /></Field>
        <div className="form-actions"><Button variant="primary" type="submit">Enregistrer</Button></div>
      </form>
    </Card>
  );
}
