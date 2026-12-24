import { useState, type FormEvent } from "react";
import { api, today, type Attachment } from "../api";
import { readBase64 } from "../files";
import { Button, Card, Empty, Field, Notice, useLoad, usePaging } from "../ui";
import { Icon } from "../Icon";

/** Supporting documents (justificatifs): the scan of an invoice, a receipt or a statement, kept as proof. */
export function Justificatifs({ year }: { year: string }) {
  const list = useLoad(() => api.attachments(year), [year]);
  const pg = usePaging(list.data);
  const [error, setError] = useState<string | null>(null);

  async function open(a: Attachment) {
    setError(null);
    try {
      await api.reveal(a.path);
    } catch (e) {
      setError(String(e));
    }
  }

  async function remove(a: Attachment) {
    setError(null);
    try {
      await api.attachmentDelete(a.id);
      list.reload();
    } catch (e) {
      setError(String(e));
    }
  }

  return (
    <>
      <Upload year={year} onDone={list.reload} onError={setError} />
      <Card title={`Justificatifs ${year}`} icon="upload">
        {(error || list.error) && <Notice>{error ?? list.error}</Notice>}
        {list.data?.length === 0 && (
          <Empty icon="upload">Aucun justificatif pour {year}. Ajoutez les scans de vos factures, reçus et relevés ci-dessus.</Empty>
        )}
        {list.data && list.data.length > 0 && (
          <table className="table">
            <thead><tr><th>Date</th><th>Référence</th><th>Libellé</th><th>Fichier</th><th /></tr></thead>
            <tbody>
              {pg.rows.map((a) => (
                <tr key={a.id}>
                  <td>{a.date}</td>
                  <td className="code">{a.reference || "—"}</td>
                  <td>{a.label}</td>
                  <td className="muted">{a.filename}</td>
                  <td className="row-actions">
                    <Button variant="subtle" onClick={() => open(a)}><Icon name="eye" size={15} />Ouvrir</Button>
                    <Button variant="subtle" className="btn-icon" onClick={() => remove(a)} aria-label="Supprimer">
                      <Icon name="trash" size={15} />
                    </Button>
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

function Upload({ year, onDone, onError }: { year: string; onDone: () => void; onError: (m: string) => void }) {
  const [date, setDate] = useState(year === new Date().getFullYear().toString() ? today() : `${year}-01-01`);
  const [reference, setReference] = useState("");
  const [label, setLabel] = useState("");
  const [files, setFiles] = useState<File[]>([]);
  const [busy, setBusy] = useState(false);

  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    try {
      for (const f of files) {
        await api.attachmentAdd({ filename: f.name, data: await readBase64(f), date, reference, label });
      }
      setFiles([]);
      setReference("");
      setLabel("");
      onDone();
    } catch (err) {
      onError(String(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Card title="Ajouter des justificatifs" icon="upload">
      <form className="form" onSubmit={submit}>
        <p className="muted">
          Scans ou photos (PDF, PNG, JPEG…). Chaque fichier est rangé par année, et reste en preuve pour le contrôle fiscal.
        </p>
        <div className="grid-3">
          <Field label="Date du document"><input type="date" value={date} onChange={(e) => setDate(e.target.value)} required /></Field>
          <Field label="Référence (N° de facture, relevé…)"><input value={reference} onChange={(e) => setReference(e.target.value)} /></Field>
          <Field label="Libellé"><input value={label} onChange={(e) => setLabel(e.target.value)} placeholder="ex. Reçu fournitures" /></Field>
        </div>
        <Field label="Fichiers" wide>
          <input type="file" multiple accept=".pdf,.png,.jpg,.jpeg,.webp,.heic,.tif,.tiff" onChange={(e) => setFiles(Array.from(e.target.files ?? []))} />
        </Field>
        <footer className="form-actions">
          <Button variant="primary" type="submit" disabled={busy || files.length === 0}>
            Ajouter {files.length > 0 ? `${files.length} fichier${files.length > 1 ? "s" : ""}` : ""}
          </Button>
        </footer>
      </form>
    </Card>
  );
}
