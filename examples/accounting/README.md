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
