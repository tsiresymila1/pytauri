import { useEffect, useState, type FormEvent } from "react";
import { api, fmt, parseCents, today, type Employee, type Payslip } from "../api";
import { Button, Card, Dialog, Empty, Field, Notice, useLoad, usePaging } from "../ui";
import { Icon } from "../Icon";
import { printDocument } from "../printer";

/** Payroll: the employees and their contribution rates, the monthly pay slips, and their settlement.
 *  The rates are the company's own: they are entered per employee, never assumed. */
export function Paie({ year }: { year: string }) {
  const [tab, setTab] = useState<"slips" | "employees">("slips");
  return (
    <>
      <div className="segmented" role="tablist">
        <button role="tab" aria-selected={tab === "slips"} className={tab === "slips" ? "on" : ""} onClick={() => setTab("slips")}>Bulletins</button>
        <button role="tab" aria-selected={tab === "employees"} className={tab === "employees" ? "on" : ""} onClick={() => setTab("employees")}>Salariés</button>
      </div>
      {tab === "slips" ? <Slips year={year} /> : <Employees />}
    </>
  );
}

function Slips({ year }: { year: string }) {
  const slips = useLoad(() => api.payslips(year), [year]);
  const employees = useLoad(() => api.employees(), []);
  const pg = usePaging(slips.data);
  const [creating, setCreating] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const open = () => setCreating(true);
    window.addEventListener("app:new", open);
    return () => window.removeEventListener("app:new", open);
  }, []);

  async function pdf(p: Payslip) {
    setError(null);
    try {
      await api.reveal(await api.payslipPdf(p.id));
    } catch (e) {
      setError(String(e));
    }
  }

  async function pay(p: Payslip) {
    setError(null);
    try {
      await api.payslipPay(p.id, today());
      slips.reload();
    } catch (e) {
      setError(String(e));
    }
  }

  return (
    <>
      {creating && (
        <NewSlip employees={employees.data ?? []} year={year}
          onDone={() => { setCreating(false); slips.reload(); }} onCancel={() => setCreating(false)} />
      )}
      <Card title={`Bulletins de paie ${year}`} icon="user">
        {(error || slips.error) && <Notice>{error ?? slips.error}</Notice>}
        {slips.data?.length === 0 && <Empty icon="user">Aucun bulletin pour {year}. Ajoutez d'abord les salariés (onglet Salariés).</Empty>}
        {slips.data && slips.data.length > 0 && (
          <table className="table">
            <thead>
              <tr><th>Période</th><th>Salarié</th><th className="num">Brut</th><th className="num">Cotis. salarié</th><th className="num">Cotis. patronales</th><th className="num">Impôt à la source</th><th className="num">Net</th><th>Statut</th><th /></tr>
            </thead>
            <tbody>
              {pg.rows.map((p) => (
                <tr key={p.id}>
                  <td>{p.period}</td>
                  <td>{p.employee}</td>
                  <td className="num">{fmt(p.gross)}</td>
                  <td className="num">{fmt(p.employee_charges)}</td>
                  <td className="num">{fmt(p.employer_charges)}</td>
                  <td className="num">{fmt(p.withholding)}</td>
                  <td className="num">{fmt(p.net)}</td>
                  <td><span className={`pill ${p.paid ? "paid" : "open"}`}>{p.paid ? "Payé" : "À payer"}</span></td>
                  <td className="row-actions">
                    <Button variant="subtle" onClick={() => pdf(p)}>PDF</Button>
                    <Button variant="subtle" onClick={() => printDocument(() => api.payslipPdf(p.id)).catch((e) => setError(String(e)))}>Imprimer</Button>
                    {!p.paid && <Button variant="subtle" onClick={() => pay(p)}><Icon name="check" size={16} />Payer</Button>}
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

function NewSlip({ employees, year, onDone, onCancel }: {
  employees: Employee[]; year: string; onDone: () => void; onCancel: () => void;
}) {
  const [employeeId, setEmployeeId] = useState<number | "">(employees[0]?.id ?? "");
  const [period, setPeriod] = useState(`${year}-${today().slice(5, 7)}`);
  const [date, setDate] = useState(today());
  const [gross, setGross] = useState("");
  const [error, setError] = useState<string | null>(null);

  async function submit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    try {
      await api.payslipCreate({ employee_id: Number(employeeId), period, date, gross: parseCents(gross) || 0 });
      onDone();
    } catch (err) {
      setError(String(err));
    }
  }

  return (
    <Card title="Nouveau bulletin" icon="user">
      <form className="form" onSubmit={submit}>
        {error && <Notice>{error}</Notice>}
        {employees.length === 0 && <Notice>Ajoutez un salarié dans l'onglet Salariés.</Notice>}
        <div className="grid-3">
          <Field label="Salarié" help="Salarié concerné par ce bulletin.">
            <select value={employeeId} onChange={(e) => setEmployeeId(Number(e.target.value))} required>
              {employees.map((x) => <option key={x.id} value={x.id}>{x.name}</option>)}
            </select>
          </Field>
          <Field label="Période (AAAA-MM)" help="Mois de paie, au format 2026-03."><input value={period} onChange={(e) => setPeriod(e.target.value)} required /></Field>
          <Field label="Date de la paie" help="Date du virement du salaire."><input type="date" value={date} onChange={(e) => setDate(e.target.value)} required /></Field>
        </div>
        <Field label="Salaire brut" help="Salaire brut du mois, avant cotisations."><input className="num" inputMode="decimal" value={gross} onChange={(e) => setGross(e.target.value)} required /></Field>
        <footer className="form-actions">
          <Button onClick={onCancel}>Annuler</Button>
          <Button variant="primary" type="submit" disabled={!employeeId}>Enregistrer le bulletin</Button>
        </footer>
      </form>
    </Card>
  );
}

function Employees() {
  const employees = useLoad(() => api.employees(), []);
  const [editing, setEditing] = useState<Employee | "new" | null>(null);
  return (
    <>
      {editing && (
        <EmployeeDialog employee={editing === "new" ? null : editing} onClose={() => setEditing(null)}
          onDone={() => { setEditing(null); employees.reload(); }} />
      )}
      <Card title="Salariés" icon="contacts" actions={<Button variant="primary" onClick={() => setEditing("new")}><Icon name="plus" size={16} />Nouveau salarié</Button>}>
        {employees.error && <Notice>{employees.error}</Notice>}
        {employees.data?.length === 0 && <Empty icon="contacts">Aucun salarié.</Empty>}
        {employees.data && employees.data.length > 0 && (
          <table className="table">
            <thead><tr><th>Nom</th><th>Poste</th><th className="num">Cotis. salarié</th><th className="num">Cotis. patronales</th><th className="num">Impôt à la source</th></tr></thead>
            <tbody>
              {employees.data.map((x) => (
                <tr key={x.id} className="clickable" onClick={() => setEditing(x)}>
                  <td>{x.name}</td><td>{x.role}</td>
                  <td className="num">{x.employee_rate} %</td><td className="num">{x.employer_rate} %</td><td className="num">{x.withholding_rate} %</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </Card>
    </>
  );
}

function EmployeeDialog({ employee, onClose, onDone }: { employee: Employee | null; onClose: () => void; onDone: () => void }) {
  const [name, setName] = useState(employee?.name ?? "");
  const [role, setRole] = useState(employee?.role ?? "");
  const [ee, setEe] = useState(String(employee?.employee_rate ?? 0));
  const [er, setEr] = useState(String(employee?.employer_rate ?? 0));
  const [wh, setWh] = useState(String(employee?.withholding_rate ?? 0));
  const [error, setError] = useState<string | null>(null);

  async function submit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    try {
      const num = (t: string) => Number(t.replace(",", ".")) || 0;
      await api.employeeSave({
        id: employee?.id, name, role,
        employee_rate: num(ee), employer_rate: num(er), withholding_rate: num(wh),
      });
      onDone();
    } catch (err) {
      setError(String(err));
    }
  }

  return (
    <Dialog title={employee ? employee.name : "Nouveau salarié"} onClose={onClose}>
      <form className="form" onSubmit={submit}>
        {error && <Notice>{error}</Notice>}
        <div className="grid-2">
          <Field label="Nom" help="Nom du salarié."><input value={name} onChange={(e) => setName(e.target.value)} required /></Field>
          <Field label="Poste" help="Fonction occupée."><input value={role} onChange={(e) => setRole(e.target.value)} /></Field>
        </div>
        <div className="grid-3">
          <Field label="Cotisations salarié (%)" help="Part des cotisations à la charge du salarié, en pourcentage du brut."><input inputMode="decimal" value={ee} onChange={(e) => setEe(e.target.value)} /></Field>
          <Field label="Cotisations patronales (%)" help="Part des cotisations à la charge de l’entreprise, en pourcentage du brut."><input inputMode="decimal" value={er} onChange={(e) => setEr(e.target.value)} /></Field>
          <Field label="Impôt à la source (%)" help="Taux du prélèvement à la source appliqué au net, tel que communiqué par l’administration."><input inputMode="decimal" value={wh} onChange={(e) => setWh(e.target.value)} /></Field>
        </div>
        <p className="muted">Taux saisis par vous, d'après vos règles de paie : l'application ne les calcule pas à votre place.</p>
        <footer className="form-actions">
          <Button onClick={onClose}>Annuler</Button>
          <Button variant="primary" type="submit">Enregistrer</Button>
        </footer>
      </form>
    </Dialog>
  );
}
