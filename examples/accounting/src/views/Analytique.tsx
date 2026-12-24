import { useState, type FormEvent } from "react";
import { api, fmt, currentYear } from "../api";
import { Button, Card, Empty, Field, Hint, Notice, useLoad } from "../ui";

type ViewProps = { year: string; canWrite: boolean };

/** Analytical axes (projects, departments…), their sections, and the result per section. */
export function Analytique({ year, canWrite }: ViewProps) {
  const axes = useLoad(() => api.axes(), []);
  const [axisCode, setAxisCode] = useState("");
  const [newAxis, setNewAxis] = useState({ code: "", name: "" });
  const [newSection, setNewSection] = useState({ axis: "", code: "", name: "" });
  const [reportYear, setReportYear] = useState(year || currentYear());
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);

  const current = axisCode || axes.data?.[0]?.code || "";
  const report = useLoad(
    () => (current ? api.sectionReport(current, reportYear) : Promise.resolve(null)),
    [current, reportYear],
  );

  async function run(action: () => Promise<unknown>, done: string) {
    setError(null);
    setMessage(null);
    try {
      await action();
      setMessage(done);
      axes.reload();
      report.reload();
    } catch (e) {
      setError(String(e));
    }
  }

  function addAxis(e: FormEvent) {
    e.preventDefault();
    run(() => api.axisCreate(newAxis.code.trim(), newAxis.name.trim()), "Axe créé.").then(() => setNewAxis({ code: "", name: "" }));
  }
  function addSection(e: FormEvent) {
    e.preventDefault();
    const axis = newSection.axis || current;
    run(() => api.sectionCreate(axis, newSection.code.trim(), newSection.name.trim()), "Section créée.")
      .then(() => setNewSection({ axis, code: "", name: "" }));
  }

  return (
    <>
      <Hint>
        L'analytique répartit les charges et les produits selon vos axes : par exemple « Projets » avec les
        sections P1, P2, ou « Services » avec Ventes, Production. Un axe se crée une fois ; les sections se créent
        ensuite. Le rapport ci-dessous donne le total par section pour l'exercice choisi.
      </Hint>
      {error && <Notice>{error}</Notice>}
      {message && <p className="muted" role="status">{message}</p>}
      <div className="grid-2">
        <Card title="Axes" icon="list">
          {axes.data && axes.data.length === 0 && <Empty icon="list">Aucun axe. Créez le premier.</Empty>}
          {axes.data && axes.data.length > 0 && (
            <table className="table">
              <thead><tr><th scope="col">Code</th><th scope="col">Nom</th><th scope="col">Sections</th></tr></thead>
              <tbody>
                {axes.data.map((a) => (
                  <tr key={a.code}>
                    <td><span className="code">{a.code}</span></td>
                    <td>{a.name}</td>
                    <td>{a.sections.map((s) => s.code).join(", ") || "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
          {canWrite && (
            <form onSubmit={addAxis} className="form grid-2">
              <Field label="Code de l'axe" help="Court et unique, par exemple PROJ ou SERV.">
                <input required value={newAxis.code} onChange={(e) => setNewAxis({ ...newAxis, code: e.target.value })} />
              </Field>
              <Field label="Nom" help="Le nom affiché dans les rapports, par exemple « Projets ».">
                <input required value={newAxis.name} onChange={(e) => setNewAxis({ ...newAxis, name: e.target.value })} />
              </Field>
              <div className="form-actions"><Button type="submit">Créer l'axe</Button></div>
            </form>
          )}
        </Card>
        <Card title="Sections" icon="book">
          {canWrite && (
            <form onSubmit={addSection} className="form grid-2">
              <Field label="Axe" help="L'axe auquel appartient la nouvelle section.">
                <select value={newSection.axis || current} onChange={(e) => setNewSection({ ...newSection, axis: e.target.value })}>
                  {(axes.data ?? []).map((a) => <option key={a.code} value={a.code}>{a.name}</option>)}
                </select>
              </Field>
              <Field label="Code de la section" help="Par exemple P1 pour le projet 1.">
                <input required value={newSection.code} onChange={(e) => setNewSection({ ...newSection, code: e.target.value })} />
              </Field>
              <Field label="Nom de la section" wide>
                <input required value={newSection.name} onChange={(e) => setNewSection({ ...newSection, name: e.target.value })} />
              </Field>
              <div className="form-actions"><Button type="submit" disabled={!current}>Créer la section</Button></div>
            </form>
          )}
        </Card>
      </div>
      <Card title="Résultat par section" icon="reports" actions={
        axes.data && axes.data.length > 0 && (
          <div className="card-actions-row">
            <Field label="Axe">
              <select value={current} onChange={(e) => setAxisCode(e.target.value)}>
                {axes.data.map((a) => <option key={a.code} value={a.code}>{a.name}</option>)}
              </select>
            </Field>
            <Field label="Exercice">
              <input value={reportYear} inputMode="numeric" onChange={(e) => setReportYear(e.target.value)} />
            </Field>
          </div>
        )
      }>
        {report.error && <Notice>{report.error}</Notice>}
        {report.data && report.data.sections.length === 0 && (
          <Empty icon="reports">Aucune écriture répartie sur cet axe pour {reportYear}.</Empty>
        )}
        {report.data && report.data.sections.length > 0 && (
          <table className="table">
            <thead><tr><th scope="col">Section</th><th scope="col" className="num">Montant</th></tr></thead>
            <tbody>
              {report.data.sections.map((s) => (
                <tr key={s.code}>
                  <th scope="row"><span className="code">{s.code}</span> {s.name}</th>
                  <td className="num">{fmt(s.amount)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </Card>
    </>
  );
}
