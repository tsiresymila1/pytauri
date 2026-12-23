# Accounting

Double-entry accounting for a small business, written in Python (SQLModel + SQLite) with a
native-looking UI (Windows 11 Fluent, macOS). Built with pytauri-next, to measure what the
framework handles and where it stops.

```bash
npm install
uv sync
uv run pytauri-next dev      # hot reload for Python and the UI
uv run pytauri-next bundle   # a standalone app (macOS)
```

- Plan comptable (simplified French PCG), journal of balanced entries, customers and suppliers,
  invoices (VAT, automatic journal entries, payment), trial balance, income statement, balance sheet.
- Money is stored in integer cents; the database is one SQLite file in the app data directory.

## Layout

```text
src-python/accounting/
  app.py              wiring: commands, database at startup, window
  db.py, models.py    SQLModel tables and the SQLite session (WAL)
  chart.py            the chart of accounts seeded at first run
  errors.py           LedgerError (shown as is) and the date rule
  services/           business rules, plain Python (no pytauri here)
    journal.py        balanced entries, closed years
    invoices.py       numbering, VAT totals, issue and payment entries
    reports.py        sums per account, trial balance, P&L, balance sheet, ledger
    closing.py        year end: result to 120/129, year locked
    tax.py            VAT summary, CA3-style period summary
    bank.py           statement CSV, import without duplicates, matching
    accounts.py       add or rename an account
    pdf.py            the invoice PDF (fpdf2)
  api/                pytauri commands, one module per domain
frontend: src/
  App.tsx             shell: sidebar, toolbar, sections
  api.ts              typed calls to the commands, formats
  views/              one file per section
  ui.tsx, Icon.tsx    primitives and the icon set (outline, currentColor)
  styles.css          tokens per OS (Fluent / Aqua) and light / dark
```

## Limits measured (pytauri-next 0.9.x + SQLModel)

- **Startup**: 0.5 to 1.1 s to open the database, create the schema and seed the chart (bundled app).
- **Bundle**: 55 MB, of which SQLAlchemy 11 MB, pytauri 13 MB, pydantic 6 MB.
- **Writes**: one commit per entry, about 3 ms each. Reports on 2 000 entries: about 2 ms.
- **Typing**: `pyright` strict reports ~230 errors, mostly "Unknown" types from SQLModel's `select()`
  (the `video-downloader` example is clean). It runs fine, but strict typing does not work with SQLModel yet.
- **Year end**: the result moves to 120/129 and the year locks. The closing entry is kept apart
  (`kind = "closing"`), so the P&L of a closed year stays readable.
- **VAT**: collected minus deductible, from accounts 44571 and 44566 only (no breakdown by rate yet).
- **Not built yet**: VAT returns in the official form (CA3), bank reconciliation, PDF invoices,
  multi-currency, user accounts. Each is a feature, not a framework limit.
