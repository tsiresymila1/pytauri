// Typed calls to the Python commands (src-python/accounting/__init__.py).
import { pyInvoke } from "pytauri-next";

export type Kind = "asset" | "liability" | "equity" | "revenue" | "expense";
export type Account = { id: number; code: string; name: string; kind: Kind };
export type Contact = { id: number; name: string; is_customer: boolean; is_supplier: boolean; email: string; tax_id: string };
export type EntryLine = { id: number; code: string; name: string; debit: number; credit: number; analytic: { axis: string; section: string; amount: number }[] };
export type Entry = { id: number; date: string; label: string; reference: string; journal: string; lines: EntryLine[] };
export const JOURNALS: Record<string, string> = { VT: "Ventes", AC: "Achats", BQ: "Banque", OD: "Opérations diverses" };
export type Aged = { contact: string; buckets: number[]; total: number };
export type QuoteLine = { description: string; quantity: number; unit_price: number; vat_rate: number };
export type Quote = {
  id: number; number: string; contact_id: number; contact: string; date: string; valid_until: string;
  currency: string; rate: number; total_ttc_fx: number;
  status: "draft" | "sent" | "accepted" | "refused" | "invoiced"; total_ht: number; total_vat: number; total_ttc: number;
  invoice_id: number | null; lines: QuoteLine[];
};
export type OpenLine = { id: number; date: string; label: string; reference: string; third: string; amount: number };
export type LetterGroup = { letter: string; lines: { date: string; label: string; amount: number }[] };
export type Reminder = {
  contact_id: number; contact: string; total: number; level: string;
  invoices: { number: string; due: string; amount: number; days_late: number; level: string }[];
};
export type Role = "admin" | "accountant" | "reader";
export type User = { id: number; username: string; full_name: string; role: Role; role_label: string; active: boolean; photo?: string };
export type AuthState = { has_users: boolean; user: User | null };
export type Asset = { id: number; label: string; acquired: string; cost: number; years: number; account_code: string; yearly: number };
export type InvoiceLine = { id: number; description: string; quantity: number; unit_price: number; vat_rate: number };
export type Invoice = {
  id: number; number: string; contact: string; contact_id: number; date: string; due: string;
  total_ht: number; total_vat: number; total_ttc: number; paid: boolean; lines: InvoiceLine[];
  kind: "invoice" | "credit"; credited: boolean; refers_to: number | null; refers_number: string | null;
  currency: string; rate: number; total_ttc_fx: number;
};
export const PAYMENT_MODES: Record<string, string> = {
  virement: "Virement", cb: "Carte bancaire", cheque: "Chèque", especes: "Espèces", prelevement: "Prélèvement",
};
export const CURRENCIES = ["EUR", "MGA", "USD"];
export type Payment = {
  id: number; date: string; amount: number; direction: "in" | "out"; mode: string; third: string;
  label: string; invoice_id: number | null; purchase_id: number | null;
};
export type Product = { id: number; code: string; label: string; unit_price: number; vat_rate: number; unit: string };
export type PurchaseInvoice = {
  id: number; number: string; contact_id: number; supplier: string; date: string; due: string; label: string;
  account_code: string; total_ht: number; total_vat: number; total_ttc: number; paid: boolean;
};
export type StatementRow = { date: string; label: string; debit: number; credit: number; balance: number };
export type Statement = { contact: string; rows: StatementRow[]; balance: number };
export type OpenItem = { id: number; number: string; third: string; due: string; amount: number; late: boolean };
export type DueItems = { receivable: OpenItem[]; payable: OpenItem[] };
export type Employee = {
  id: number; name: string; role: string; employee_rate: number; employer_rate: number; withholding_rate: number;
};
export type Payslip = {
  id: number; employee_id: number; employee: string; period: string; date: string; gross: number;
  employee_charges: number; employer_charges: number; withholding: number; net: number; paid: boolean;
};
export type Paged<T> = { rows: T[]; total: number };
export type PaymentsPage = Paged<Payment> & { in_total: number; out_total: number };
export type Forecast = {
  balance: number; months: { month: string; in: number; out: number; end: number }[];
  later_in: number; later_out: number; today: string;
};
export type TrialRow = { code: string; name: string; kind: Kind; debit: number; credit: number };
export type Amount = { code: string; name: string; amount: number };
export type Income = { revenue: Amount[]; expense: Amount[]; total_revenue: number; total_expense: number; result: number };
export type Balance = {
  assets: Amount[]; liabilities: Amount[]; equity: Amount[]; result: number;
  total_assets: number; total_liabilities_equity: number;
};
export type Company = {
  name: string; address: string; siret: string; vat_number: string; email: string; iban: string; legal_mention: string;
  logo?: string;
};
export type Attachment = { id: number; date: string; reference: string; label: string; filename: string; path: string };
export type Ca3 = {
  start: string; end: string; sales: { rate: number; base: number; vat: number }[]; base_total: number;
  collected: number; deductible: number; due: number; journal_collected: number; consistent: boolean;
};
export type Unmatched = { id: number; date: string; label: string; amount: number };
export type BookLine = { date: string; label: string; amount: number };
export type Reconciliation = {
  matched: number; unmatched_bank: Unmatched[]; unmatched_book: BookLine[]; statement_total: number;
};
export type Dashboard = {
  year: string; closed: boolean; revenue: number; expense: number; result: number; receivable: number; cash: number;
  open_invoices: number; overdue_invoices: number; overdue_amount: number;
};
export type LedgerRow = { date: string; label: string; reference: string; debit: number; credit: number; balance: number };

/** Parameters of the company file (keys in services/settings.py). */
export type Settings = Record<string, string>;
export type BudgetRow = { code: string; name: string; kind: string; budget: number; actual: number; gap: number };
export type BudgetReport = { year: number; rows: BudgetRow[] };
export type Axis = { code: string; name: string; sections: { code: string; name: string }[] };
export type SectionReport = { axis: string; sections: { code: string; name: string; amount: number }[] };
export type ExchangeRate = { currency: string; day: string; rate: number };
export type Ca3FrResult = { start: string; end: string; lines: Record<string, number>; unconfirmed: string[] };

export type ExportKind = "trial-balance" | "entries" | "invoices" | "purchases" | "contacts" | "accounts";
export type Hit = { screen: string; kind: string; title: string; position: number; subtitle: string; date: string; amount: number | null };

export const api = {
  search: (text: string) => pyInvoke<Hit[]>("search", { text }),
  authState: () => pyInvoke<AuthState>("auth_state"),
  setup: (body: { username: string; full_name: string; password: string }) => pyInvoke<User>("auth_setup", body),
  login: (username: string, password: string) => pyInvoke<User>("auth_login", { username, password }),
  logout: () => pyInvoke<void>("auth_logout"),
  users: () => pyInvoke<User[]>("users"),
  userSave: (u: { id?: number; username: string; full_name: string; role: Role; active: boolean; password?: string }) =>
    pyInvoke<User>("user_save", u),
  accounts: () => pyInvoke<Account[]>("accounts"),
  contacts: () => pyInvoke<Contact[]>("contacts"),
  contactSave: (c: Partial<Contact> & { name: string }) => pyInvoke<Contact>("contact_save", c),
  entries: (year?: string, page = 0, size = 25) => pyInvoke<Paged<Entry>>("entries", { year: year ?? null, page, size }),
  entryPost: (body: { date: string; label: string; reference?: string; journal?: string; lines: { code: string; debit: number; credit: number }[] }) =>
    pyInvoke<{ id: number }>("entry_post", body),
  invoices: (year?: string, page = 0, size = 25, kind?: "invoice" | "credit") =>
    pyInvoke<Paged<Invoice>>("invoices", { year: year ?? null, page, size, kind: kind ?? null }),
  invoiceIssue: (body: { contact_id: number; date: string; due: string; currency: string; rate: number;
    lines: { description: string; quantity: number; unit_price: number; vat_rate: number }[] }) =>
    pyInvoke<{ id: number; number: string }>("invoice_issue", body),
  invoicePay: (id: number, date: string, mode: string) => pyInvoke<{ id: number; number: string }>("invoice_pay", { id, date, mode }),
  purchases: (year?: string, page = 0, size = 25) =>
    pyInvoke<Paged<PurchaseInvoice>>("purchases", { year: year ?? null, page, size }),
  purchaseCreate: (body: { contact_id: number; date: string; due: string; number: string; label: string; account_code: string; ht: number; vat_rate: number; currency: string; rate: number }) =>
    pyInvoke<{ id: number; number: string }>("purchase_create", body),
  purchasePay: (id: number, date: string, mode: string) => pyInvoke<{ id: number; number: string }>("purchase_pay", { id, date, mode }),
  payments: (year?: string, page = 0, size = 25) =>
    pyInvoke<PaymentsPage>("payments", { year: year ?? null, page, size }),
  products: () => pyInvoke<Product[]>("products"),
  productSave: (p: Partial<Product> & { code: string; label: string; unit_price: number; vat_rate: number }) => pyInvoke<Product>("product_save", p),
  productDelete: (id: number) => pyInvoke<void>("product_delete", { id }),
  statement: (contactId: number, year: string) => pyInvoke<Statement>("statement", { contact_id: contactId, year }),
  treasury: () => pyInvoke<Forecast>("treasury"),
  dueItems: () => pyInvoke<DueItems>("due_items"),
  employees: () => pyInvoke<Employee[]>("employees"),
  employeeSave: (e: Partial<Employee> & { name: string }) => pyInvoke<Employee>("employee_save", e),
  payslips: (year?: string) => pyInvoke<Payslip[]>("payslips", { year: year ?? null }),
  payslipCreate: (body: { employee_id: number; period: string; date: string; gross: number }) =>
    pyInvoke<{ id: number }>("payslip_create", body),
  payslipPay: (id: number, date: string) => pyInvoke<{ id: number }>("payslip_pay", { id, date }),
  payslipPdf: (id: number) => pyInvoke<string>("payslip_pdf", { id }),
  statementCsv: (contactId: number, year: string) => pyInvoke<string>("statement_csv", { contact_id: contactId, year }),
  dashboard: (year: string) => pyInvoke<Dashboard>("dashboard", { year }),
  dashboardMonthly: (year: string) => pyInvoke<{ month: string; revenue: number; expense: number }[]>("dashboard_monthly", { year }),
  company: () => pyInvoke<Company>("company_get"),
  companySave: (c: Company) => pyInvoke<Company>("company_save", c),
  invoicePdf: (id: number) => pyInvoke<string>("invoice_pdf", { id }),
  invoicePreview: (id: number) => pyInvoke<string>("invoice_preview", { id }),
  accountSave: (a: { code: string; name: string; kind: Kind }) => pyInvoke<Account>("account_save", a),
  reveal: (path: string) => pyInvoke<void>("reveal", { path }),
  companyLogoSave: (data: string) => pyInvoke<{ ok: boolean }>("company_logo_save", { data }),
  backupCreate: () => pyInvoke<string>("backup_create"),
  backupRestore: (data: string) => pyInvoke<{ ok: boolean; restart: boolean }>("backup_restore", { data }),
  companyLogoRemove: () => pyInvoke<{ ok: boolean }>("company_logo_remove"),
  profilePhotoSave: (data: string) => pyInvoke<{ ok: boolean }>("profile_photo_save", { data }),
  attachments: (year?: string) => pyInvoke<Attachment[]>("attachments", { year: year ?? null }),
  attachmentAdd: (body: { filename: string; data: string; date: string; reference: string; label: string }) =>
    pyInvoke<Attachment>("attachment_add", body),
  attachmentDelete: (id: number) => pyInvoke<void>("attachment_delete", { id }),
  printers: () => pyInvoke<{ default: string | null; printers: string[] }>("printers"),
  printFile: (path: string, printer: string | null) => pyInvoke<void>("print_file", { path, printer }),
  documentsDir: () => pyInvoke<string>("documents_dir"),
  exportFec: (year: string) => pyInvoke<string>("export_fec", { year }),
  aged: (asOf: string) => pyInvoke<Aged[]>("aged_receivables", { as_of: asOf }),
  credit: (id: number, date: string, reason: string, lines?: { description: string; quantity: number; unit_price: number; vat_rate: number }[]) =>
    pyInvoke<{ id: number; number: string }>("invoice_credit", { id, date, reason, lines: lines ?? null }),
  quotes: (page = 0, size = 25) => pyInvoke<Paged<Quote>>("quotes", { page, size }),
  quoteCreate: (body: { contact_id: number; date: string; valid_until: string; currency: string; rate: number; lines: QuoteLine[] }) =>
    pyInvoke<{ id: number; number: string }>("quote_create", body),
  quoteStatus: (id: number, status: string) => pyInvoke<Quote>("quote_status", { id, status }),
  quoteToInvoice: (id: number, date: string, due: string) => pyInvoke<{ id: number; number: string }>("quote_to_invoice", { id, date, due }),
  lettingOpen: (account: string, contactId?: number | null) => pyInvoke<OpenLine[]>("lettering_open", { account, contact_id: contactId ?? null }),
  lettering: (account: string) => pyInvoke<LetterGroup[]>("lettering_list", { account }),
  letter: (lineIds: number[]) => pyInvoke<string>("lettering_letter", { line_ids: lineIds }),
  unletter: (letter: string) => pyInvoke<number>("lettering_unletter", { letter }),
  reminders: (asOf: string) => pyInvoke<Reminder[]>("reminders", { as_of: asOf }),
  reminderPreview: (contactId: number, asOf: string) => pyInvoke<string>("reminder_preview", { contact_id: contactId, as_of: asOf }),
  reminderSave: (contactId: number, asOf: string) => pyInvoke<string>("reminder_save", { contact_id: contactId, as_of: asOf }),
  assets: () => pyInvoke<Asset[]>("assets"),
  assetCreate: (a: { label: string; acquired: string; cost: number; years: number; account_code?: string }) => pyInvoke<Asset>("asset_create", a),
  depreciationBook: (year: string) => pyInvoke<{ entries: number[] }>("depreciation_book", { year }),
  ca3: (start: string, end: string) => pyInvoke<Ca3>("ca3", { start, end }),
  bankImport: (text: string) => pyInvoke<{ added: number; read: number }>("bank_import", { text }),
  bankReconcile: () => pyInvoke<Reconciliation>("bank_reconcile"),
  closeYear: (year: string) => pyInvoke<{ entry_id: number | null }>("close_year", { year }),
  trialBalance: (year?: string) => pyInvoke<TrialRow[]>("trial_balance", { year: year ?? null }),
  income: (year?: string) => pyInvoke<Income>("income_statement", { year: year ?? null }),
  balance: (year?: string) => pyInvoke<Balance>("balance_sheet", { year: year ?? null }),
  ledger: (code: string, year?: string) => pyInvoke<{ code: string; name: string; rows: LedgerRow[]; balance: number }>("ledger_of", { code, year: year ?? null }),
  exportCsv: (report: ExportKind, year?: string) => pyInvoke<string>("export_csv", { report, year: year ?? null }),
  // --- parameters, modules --------------------------------------------------------
  settings: () => pyInvoke<Settings>("get_settings"),
  settingsSave: (values: Partial<Settings>) => pyInvoke<Settings>("save_settings", values),
  // --- budget ---------------------------------------------------------------------
  budgetSave: (year: number, lines: { code: string; month: number; amount: number }[]) =>
    pyInvoke<number>("save_budget", { year, lines }),
  budgetVsActual: (year: number) => pyInvoke<BudgetReport>("budget_vs_actual", { year }),
  budgetGrid: (year: number) => pyInvoke<Record<string, number[]>>("budget_grid", { year }),
  // --- analytics ------------------------------------------------------------------
  axes: () => pyInvoke<Axis[]>("list_axes"),
  axisCreate: (code: string, name: string) => pyInvoke<unknown>("create_axis", { code, name }),
  sectionCreate: (axis: string, code: string, name: string) => pyInvoke<unknown>("create_section", { axis, code, name }),
  allocateLine: (line_id: number, axis: string, parts: { section: string; amount: number }[]) =>
    pyInvoke<number>("allocate_line", { line_id, axis, parts }),
  sectionReport: (axis: string, year?: string) => pyInvoke<SectionReport>("section_report", { axis, year: year ?? null }),
  // --- currencies -----------------------------------------------------------------
  rates: () => pyInvoke<ExchangeRate[]>("exchange_rates"),
  rateSet: (currency: string, day: string, rate: number) => pyInvoke<ExchangeRate>("set_exchange_rate", { currency, day, rate }),
  revalue: (currency: string, day: string) => pyInvoke<number | null>("revalue_currency", { currency, day }),
  reverseRevaluations: (year: string) => pyInvoke<number>("reverse_revaluations", { year }),
  // --- VAT return (France) ----------------------------------------------------------
  ca3Fr: (body: { start: string; end: string; refund_requested: number; carried_credit: number; excise_credit: number; taxes_assimilees: number }) =>
    pyInvoke<Ca3FrResult>("ca3_fr", body),
};

// --- formats ---------------------------------------------------------------------

// The company's book currency (parameter `currency`), set when the settings load.
let BOOK = "EUR";
export const bookCurrency = () => BOOK;
export const setBookCurrency = (code: string) => { BOOK = code; };
/** The short symbol shown after amounts and in labels: € for the euro, Ar for the ariary. */
export const symbolOf = (code: string) => ({ EUR: "€", MGA: "Ar", USD: "$US" } as Record<string, string>)[code] ?? code;
const numbers = new Intl.NumberFormat("fr-FR", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
/** Cents in the book currency: "1 234,50 €" (or "1 234,50 Ar"). */
export const fmt = (cents: number) => `${numbers.format(cents / 100)}\u00a0${symbolOf(BOOK)}`;
/** Cents in any currency, e.g. "1 234,50 $US". */
export const fmtIn = (cents: number, code: string) => `${numbers.format(cents / 100)}\u00a0${symbolOf(code)}`;

/** "1 234,5" or "1234.50" to cents; NaN when not a number. */
export function parseCents(text: string): number {
  const n = Number(text.replace(/\s/g, "").replace(",", "."));
  return Number.isFinite(n) ? Math.round(n * 100) : NaN;
}

export const today = () => new Date().toISOString().slice(0, 10);
export const addDays = (iso: string, days: number) => {
  const d = new Date(iso + "T00:00:00");
  d.setDate(d.getDate() + days);
  return d.toISOString().slice(0, 10);
};
export const currentYear = () => String(new Date().getFullYear());
