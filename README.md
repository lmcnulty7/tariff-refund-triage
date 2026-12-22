# Trade Duty Recovery Workbench

**Takes an importer's customs entries and shows what duty can be recovered or must be corrected, and what to do first.**

> **All entry-level data is synthetic.** The three importers, their brokers, suppliers, parts, invoices and exports are fictional. HTS numbers, duty rates, Chapter 99 headings, deadlines and court rulings are real, fetched from primary sources and listed in [SOURCES.md](SOURCES.md). Portfolio project, not legal advice, not affiliated with any firm. Analysis date and rules as of 2026-12-20.

**Live site:** [tariff-refund-triage.pages.dev](https://tariff-refund-triage.pages.dev) (nothing to install). Every list on a page is a CSV download. In the repository the same pages are generated into `reports/`.

Built with Claude Code under my direction: I set the scope and rules, reviewed the sources and can explain every part. The reasoning behind each choice is in [DECISIONS.md](DECISIONS.md).

## What it answers

| Question | Result on the synthetic data | Page |
|---|---|---|
| What has to be filed in the next 30 days, for which importer and through which broker? | 585 filings: $7.2M to recover; $55K owed; $863K in dispute | [Filing calendar](https://tariff-refund-triage.pages.dev/calendar.html) |
| Which filing errors can still be corrected, with which tool, and by when? | $1.78M to recover and $1.85M owed across 1,662 corrections; 153 due within 30 days | [Corrections](https://tariff-refund-triage.pages.dev/corrections.html) |
| How much duty comes back on imported goods that were exported again, and what proof is missing? | $2.30M identified: $1.44M ready to claim, $866K after a CAPE claim or a correction on the same entry; $188K more needs inventory records | [Drawback](https://tariff-refund-triage.pages.dev/drawback.html) |
| Which tariffs apply after IEEPA, what did these importers pay, and was it filed correctly? | $46.6M paid; 231 filing errors: $358K paid and not owed, $99K owed and not filed | [2026 tariffs](https://tariff-refund-triage.pages.dev/tariffs-2026.html) |
| What keeps a refund of the Section 122 surcharge possible, and by which date? | $9.9M in dispute on 1,214 entries, 119 of them liquidating within 30 days. Dates to act by, not a refund estimate | [Section 122 refund deadlines](https://tariff-refund-triage.pages.dev/section122.html) |
| How much IEEPA duty can be recovered, by which route, and which entries are due first? | $79.2M paid: $40.5M ready to claim, $9.4M needs a filing error settled first, $29.2M waiting for CBP, $120K past its last day; $16.9M has a deadline within 90 days | [IEEPA refunds](https://tariff-refund-triage.pages.dev/ieepa.html) |
| Do the checks find the errors? | 14 checks caught 97.8% of 5,197 planted filing errors at 99.4% precision | [Full report](https://tariff-refund-triage.pages.dev/full_report.html) |

The data: 11,994 entries and 59,252 entry lines for three importers, 2024-01 to 2026-12-18, with entered value of $1.24B and $258.5M of duty.

Each dollar figure says where it stands: ready to file, needs a step first, waiting on CBP or a court, or closed. Duty to recover and duty owed are never added together.

## How to run

```bash
make all      # venv, reference pulls, synthetic data, warehouse, validations, analytics, T-SQL, deliverables, lint, tests
make app      # Streamlit app: "Action list" (default) and "Supporting analysis" (data quality, drawback, USMCA, scenarios)
make report   # rebuild reports/: the home page, the topic pages and full_report.html
make site     # rebuild site/ (the same pages with web links, plus the list downloads) for Cloudflare Pages
make csharp   # check V03 in C# with LINQ (part of make all; skipped with a message if .NET is not in ./.dotnet)
```

Requires Python 3.11+. `make all` creates `.venv` (with `uv` when available) and works offline from the committed USITC caches in `data/raw/`. The trade-flow context table (UN Comtrade, or Census when `CENSUS_API_KEY` is set) is fetched live and not committed; nothing downstream depends on it. Data terms and attribution are in [DATA_SOURCES.md](DATA_SOURCES.md).

## Why these questions

On 2026-02-20 the Supreme Court held in *Learning Resources, Inc. v. Trump* that IEEPA does not authorize tariffs, and CBP opened CAPE, a refund process in ACE. Which route an entry takes depends on its liquidation status and timing, and a class relief order of 2026-12-18 changed the route for importers with no court case of their own. IEEPA collection ended on 2026-02-23. The same entries then paid a Section 122 surcharge (held unlawful for three importers, on appeal), two 2026 Section 301 actions and Section 232 duties, some of them filed wrong. Filing errors can be corrected only inside set windows, and duty on goods exported again can come back as drawback. Each page takes one of these and turns it into a list of what to file, for whom and by when.

## Method

1. **Reference data** (`src/refdata/`, `data/reference/`). HTSUS lines and general rates from the USITC HTS REST API; a 171-row table of the IEEPA Chapter 99 headings (9903.01 and 9903.02) with program, country scope, dates, rate and source, each heading checked against the live HTS; refund rules in `config/refund_rules.yaml`, each with a source URL and confidence.
2. **Synthetic data** (`src/synth/`). Seeded generator for three importers, 59,252 lines from 2024-01 to 2026-12-18, shaped like ACE entry summary data (header, line, one tariff row per HTS number) plus ERP part master, invoices and exports. Chapter 99 rows come from the duty stack engine (`src/common/tariff_stack.py`): IEEPA with stacking for China and the 15% all-in structure for the EU, Japan and Korea, then Section 122, Section 301 and Section 232 with their exemption and cap headings. The first date range (to 2026-06) is fixed: later months are appended on a separate random stream, and a test compares the original entries with a recorded fingerprint. Defects are injected with a ground-truth log.
3. **Warehouse** (`sql/duckdb/`). DuckDB `raw` to `staging` to `marts`. IEEPA duty is identified by joining the Chapter 99 number to the reference table, as with real ACE data. Every SQL file is transpiled to T-SQL in `sql/tsql/` with sqlglot (patched where SQL Server rejected the output, two hand-tuned files in `sql/tsql_overrides/`) and runs on Azure SQL.
4. **Validation** (`sql/duckdb/30_validation/`, `src/validation/`). 14 checks write one exception report each to `outputs/exceptions/`; rapidfuzz finds near-duplicate parts classified differently; four checks compare filings with the 2026 duty stack.
5. **Analytics** (`src/analytics/`). A rule engine applies the YAML recovery paths (first match wins), computes deadlines and ranks the action list (deadline bucket, then duty; mirrored in `sql/duckdb/40_analytics/03_refund_action_rank.sql`); a drawback ledger (`src/analytics/drawback.py`) places each export shipment on import lines by direct identification or substitution under `config/drawback_rules.yaml`; USMCA utilization finds missed SPI claims; a scenario model re-prices landed cost against the duty stack in force on the analysis date; the Section 122 refund deadlines (`src/analytics/s122_calendar.py`) list the dates that keep a refund possible; a correction router (`src/analytics/corrections.py`) prices each filing error and picks the tool, owner and last day from `config/correction_rules.yaml`.
6. **Deliverables** (`src/deliver/`, `app/`). Plain labels from `src/common/labels.py` (company names, routes, issue phrases) on everything a reader sees, while the data keeps its codes. A static site (home page, filing calendar, four topic pages and a full report of the evidence), a Streamlit app, Power BI star schema, and docs rendered from templates with numbers from `outputs/metrics.json`, so this README cannot drift from the outputs.

## Limitations

- Synthetic data. Section 232 is modeled only from 2026-02-24 (auto parts) and 2026-04-06 (steel and aluminum articles), so 2025 entries carry IEEPA duty on goods that were Section 232 goods then. IEEPA product carve-outs (energy, potash, Annex II, U.S. content), transshipment rates, FTZ entries, use-based exemptions and per-year MPF limits are not modeled (DECISIONS.md D013, D014, D064, D076, D077).
- The 2026 duty stack was verified against the CBP messages and Federal Register documents that announce each heading, not against the live HTS, because the USITC API refused requests on 2026-12-20 (D074). The China Section 301 duty is assigned by HTS chapter. Stacking the forced-labor duty on the China and Brazil Section 301 duties is medium confidence.
- The class route is not open yet: CBP has about 90 days from 2026-12-18 to accept class members' declarations, and the government reserved its appeal rights. The fallback deadlines use the deposit date (proxied by entry date) for the two-year court limit, the most conservative choice, because the accrual date is unsettled.
- Refund interest under 19 U.S.C. 1505(c) is paid by CBP but not estimated here.
- Corrections. Entry date stands in for the date of importation, every entry is treated as paid, and prior disclosure carries no deadline. Rejected or reverted PSCs, reason codes, reconciliation entries and suspended AD/CVD entries are not modeled; the two brokers of an importer share its entry-number prefix.
- Drawback. Unused merchandise drawback (19 U.S.C. 1313(j)), 99% of eligible duty. Exports outside Canada and Mexico are claimed by substitution on the 8-digit HTS, limited to the lesser of the duty paid on the import (averaged per unit over the entry line) and the duty the exported article would pay if imported. Exports to Canada and Mexico cannot be claimed by substitution (19 U.S.C. 1313(j)(4)(A)); they are claimed by direct identification of the import lot, in full when exported in the same condition (19 CFR 182.45(b)). Shipments with no lot reference are sized by first-in first-out and kept out of the claimable figure. IEEPA and Section 232 duty are excluded. The same part number exported is taken to mean unused and in the same condition; entry date stands in for the date of importation; merchandise processing fee and taxes are left out; the exported-article side of the limit follows the wording of CBP's FAQ (medium confidence); first-in first-out sizing has no domestic withdrawals to work with; manufacturing drawback and claim history are not modeled.
- Section 122. Scheduled liquidation dates are synthetic; the court-action clock starts at entry date, the conservative reading; interest on a refund is not estimated; the calendar does not predict the appeal or the proposed class action; no filing history is modeled.
- Rules change. The rules live in five files in `config/` (refund routes, the 2026 duty stack, corrections, drawback, Section 122), each rule with its source, so an update is a config edit and a rerun.

## Repo map

| path | what |
|---|---|
| `config/` | `refund_rules.yaml` (recovery paths), `tariff_stack.yaml` (the 2026 duty stack), `correction_rules.yaml` (PSC, protest, 1520(d), prior disclosure), `drawback_rules.yaml` (provision, methods, limits, windows), `s122_rules.yaml` (Section 122 litigation status and options), `ieepa_synth_schedule.csv`, `synth.yaml`, `analytics.yaml`, `site.yaml` |
| `data/reference/` | IEEPA Chapter 99 table and notes, refund paths summary, HTS pull, duty stack headings (`stack_ch99.csv`) and product scope (`stack_scope.csv`) |
| `data/raw/` | cached API responses (offline fallback); `tariff_stack/` holds the CBP messages, product lists and Federal Register texts behind the duty stack |
| `src/` | `refdata`, `synth`, `warehouse`, `validation`, `analytics`, `deliver`, `azure_deploy` |
| `sql/duckdb/`, `sql/tsql/`, `sql/tsql_overrides/` | staging, marts, validation, triage and analytics SQL; T-SQL transpiles; hand-tuned T-SQL for Azure SQL |
| `app/` | Streamlit app (`main.py`, two pages in `app_pages/`) |
| `reports/` | the pages as generated: home, Filing calendar, Corrections, Drawback, 2026 tariffs, Section 122 refund deadlines, IEEPA refunds and Full report |
| `deliverables/` | client memo, one-pager |
| `exports/powerbi/`, `handoff/` | star schema exports; Power BI, Alteryx and Power Automate build guides; deployed ADF definitions and a Fabric reference layout |
| `scripts/` | `azure_up.sh` (create and load the Azure deployment, idempotent), `azure_down.sh` (delete it) |
| `csharp/OriginCheck/` | validation check V03 in C# with LINQ |
| `docs/domain/` | customs primers (entry lifecycle, HTS and GRIs, Chapter 99, valuation, origin and USMCA, drawback, FTZ, export controls, IEEPA ruling, the 2026 tariff stack) |
| `docs/learn/` | module walkthroughs, review questions, SQL katas |
| `exercises/classification/` | 20 classification exercises with GRI reasoning and CBP rulings |
| `docs/data_dictionary.md` | the tables and their fields |
| `site/` | static site served by Cloudflare Pages, built from the reports by `make site`; `site/data/` holds the lists the pages offer as CSV downloads |
| `DECISIONS.md`, `SOURCES.md`, `DATA_SOURCES.md`, `LICENSE` | decisions log, sources for every rule, data terms and attribution, MIT license |

## Azure deployment

The pipeline was deployed and run on Azure on 2026-11-23: raw files in ADLS Gen2, an Azure Data Factory pipeline (Copy, stored procedure, mapping data flow) using its managed identity, and the transpiled T-SQL executed in Azure SQL Database. Its results matched the local run of that date exactly (41 of 41 figures, `outputs/azure_reconciliation.csv`). That is a dated record: the data and rules have changed since, and the deployment was deleted before publication. Architecture, the pipeline run record, costs and a demo script are in [docs/azure_deployment.md](docs/azure_deployment.md).
