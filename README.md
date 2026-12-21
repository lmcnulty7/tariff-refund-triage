# Tariff Refund Triage

**$79.2M of IEEPA duty is recoverable across three importers; $26.2M has a filing deadline within 90 days.**

> **All entry-level data is synthetic.** The three importers, their suppliers, parts, invoices and exports are fictional. HTS numbers, duty rates, Chapter 99 headings and refund rules are real, fetched from primary sources and listed in [SOURCES.md](SOURCES.md). Portfolio project, not legal advice, not affiliated with any firm. Analysis date: 2026-11-22.
>
> **Rules as of 2026-11-22.** Refund routes reflect the rules as of 2026-11-22, and the rules have changed since. After certifying a class of IEEPA importers on 2026-10-08, the Court of International Trade on 2026-12-18 ordered CBP to reliquidate class members' entries liquidated more than 80 days ago once a CAPE declaration is accepted (Freestyle World, Slip Op. 26-156). CBP has 60 days to program CAPE and 30 more to announce it is ready, and the government reserved its appeal rights. The File protest and File at CIT routes predate that order and are not yet updated for it.

**Live site:** [tariff-refund-triage.pages.dev](https://tariff-refund-triage.pages.dev) (the one-screen summary and the full report, nothing to install). In the repo, the same pages are [reports/ieepa_refund_triage_report.html](reports/ieepa_refund_triage_report.html) (one screen: headline, three numbers, deadline chart, top 10 actions) and the [full report](reports/full_report.html).

This project takes ACE-style entry data, isolates IEEPA duty at line level, sorts every entry into one of four routes (claim in CAPE, file a protest, file at the Court of International Trade, or review the filing first) and ranks the work by deadline, then dollars. It also screens for drawback, missed USMCA claims and data quality defects, and models tariff scenarios.

Built with Claude Code under my direction: I set the scope and rules, reviewed the sources and can explain every part. The reasoning behind each choice is in [DECISIONS.md](DECISIONS.md).

## Problem

On 2026-02-20 the Supreme Court held in *Learning Resources, Inc. v. Trump* that IEEPA does not authorize tariffs. CBP stopped collecting IEEPA duties for goods entered on or after 2026-02-24 and opened CAPE, a refund process in ACE. Which route an entry takes depends on its liquidation status and timing: CAPE accepts unliquidated entries and entries liquidated within the last 80 days; after that an importer needs a protest (within 180 days of liquidation) and, in practice, a 28 U.S.C. 1581(i) action at the CIT (two years from accrual). Liquidation did not stop, so every Friday more entries cross the 80-day line. An importer needs to know, entry by entry, how much IEEPA duty it paid, which path applies and how many days are left.

## Results

| | |
|---|---|
| Entries / lines analysed | 10,139 / 50,009 (entered value $1.05B, total duty $190.5M) |
| IEEPA duty paid, all recoverable on paper | **$79.2M** on 3,808 entries, 42% of all duty |
| Deadline within 90 days | **$26.2M** (1,275 entries; $1.7M due within 7 days) |
| Held up by filing errors (entries with a data-quality flag) | $15.9M (876 entries) |
| Duty overpaid on missed USMCA claims | $1.0M, of which $221K still inside the 1-year post-importation window |

**By route.** Seven detailed rules in `config/refund_rules.yaml` collapse to four routes a client acts on:

| Route | IEEPA duty | Entries | When it applies |
|---|---:|---:|---|
| Claim in CAPE | $52.4M | 2,246 | unliquidated, or liquidated within 80 days; includes $22.1M of CAPE Phase 3 for the importer with its own CIT case (medium confidence) |
| File protest | $10.0M | 515 | liquidated 81 to 180 days ago, no protest yet |
| File at CIT | $16.3M | 870 | past the protest window; 28 U.S.C. 1581(i) action within two years |
| Review filing first | $505K | 177 | IEEPA duty line on an entry dated outside the IEEPA collection window (a filing error) |

**Ranking.** The action list (`outputs/refund_action_list.csv`) ranks by deadline bucket first (due within 7 days, 8 to 30, 31 to 90, over 90, no deadline yet, deadline passed), then by IEEPA duty within each bucket. A $1K entry due tomorrow ranks above a $900K entry due in 15 days: missing a near deadline pushes an entry onto a slower, costlier route, while the larger refund still has time. $36.4M has no deadline yet (unliquidated entries and CAPE Phase 3).

**Data quality.** 10 automated checks caught 97.5% of the 4,240 planted filing errors with 99.4% precision (4,451 exceptions in all). Per check, scored against the generator's ground-truth defect log (mean precision 0.996, mean recall 0.950):

| check | flagged | planted | caught | precision | recall |
|---|---:|---:|---:|---:|---:|
| part filed under several HTS codes | 570 | 567 | 567 | 0.995 | 1.000 |
| manufacturer ID missing | 474 | 472 | 472 | 0.996 | 1.000 |
| origin differs from part master | 621 | 617 | 617 | 0.994 | 1.000 |
| duplicate line | 296 | 296 | 296 | 1.000 | 1.000 |
| value does not match invoice | 504 | 601 | 499 | 0.990 | 0.830 |
| IEEPA duty line missing | 179 | 179 | 179 | 1.000 | 1.000 |
| IEEPA duty outside its dates | 324 | 322 | 322 | 0.994 | 1.000 |
| USMCA claim not made | 1,177 | 1,168 | 1,168 | 0.992 | 1.000 |
| near-duplicate part numbers | 13 | 18 | 13 | 1.000 | 0.722 |

The misses are deliberate hard cases. Undervaluation of 1 to 2 percent sits inside the 2 percent tolerance of the invoice value check, and near-duplicate parts whose model code was re-keyed with a hyphen defeat the near-duplicate check. Fuzzy description matching alone would flag 50 pairs at 0.36 precision; requiring the model codes to agree raises precision to 1.0. The residual false positives are duplicate lines that copy another defect. Because the checks and the generator share one rule set, these scores measure whether the checks are implemented correctly, not how they would perform on real client data.

The client memo is in [deliverables/client_memo.md](deliverables/client_memo.md).

## How to run

```bash
make all      # venv, reference pulls, synthetic data, warehouse, validations, analytics, T-SQL, deliverables, lint, tests
make app      # Streamlit app: "Action list" (default) and "Supporting analysis" (data quality, drawback, USMCA, scenarios)
make report   # rebuild reports/ieepa_refund_triage_report.html (summary) and reports/full_report.html
make site     # rebuild site/ (the same two pages, with web links) for Cloudflare Pages
make csharp   # check V03 in C# with LINQ (part of make all; skipped with a message if .NET is not in ./.dotnet)
```

Requires Python 3.11+. `make all` creates `.venv` (with `uv` when available) and works offline from the committed USITC caches in `data/raw/`. The trade-flow context table (UN Comtrade, or Census when `CENSUS_API_KEY` is set) is fetched live and not committed; nothing downstream depends on it. Data terms and attribution are in [DATA_SOURCES.md](DATA_SOURCES.md).

## Azure deployment

The same pipeline runs on Azure: raw files in ADLS Gen2, an Azure Data Factory pipeline (Copy, stored procedure, mapping data flow) using its managed identity, and the transpiled T-SQL executed in Azure SQL Database, whose results match the local run exactly (41 of 41 figures, `outputs/azure_reconciliation.csv`). Architecture, the pipeline run record, costs and a demo script are in [docs/azure_deployment.md](docs/azure_deployment.md).

## Method

1. **Reference data** (`src/refdata/`, `data/reference/`). HTSUS lines and general rates from the USITC HTS REST API; a 171-row table of every IEEPA Chapter 99 heading (9903.01 and 9903.02) with program, country scope, dates, rate and source, each heading checked against the live HTS; refund rules in `config/refund_rules.yaml`, each with a source URL and confidence.
2. **Synthetic data** (`src/synth/`). Seeded generator for three importers, about 50,000 lines from 2024-01 to 2026-06, shaped like ACE entry summary data (header, line, one tariff row per HTS number) plus ERP part master, invoices and exports. Chapter 99 lines follow the researched schedule, including stacking for China and the 15% all-in structure for the EU, Japan and Korea. Defects are injected with a ground-truth log.
3. **Warehouse** (`sql/duckdb/`). DuckDB `raw` to `staging` to `marts`. IEEPA duty is identified by joining the Chapter 99 number to the reference table, as with real ACE data. Every SQL file is transpiled to T-SQL in `sql/tsql/` with sqlglot (patched where SQL Server rejected the output, two hand-tuned files in `sql/tsql_overrides/`) and runs on Azure SQL.
4. **Validation** (`sql/duckdb/30_validation/`, `src/validation/`). Ten checks write one exception report each to `outputs/exceptions/`; rapidfuzz finds near-duplicate parts classified differently.
5. **Analytics** (`src/analytics/`). A rule engine applies the YAML recovery paths (first match wins), computes deadlines and ranks the action list (deadline bucket, then duty; mirrored in `sql/duckdb/40_analytics/03_refund_action_rank.sql`); drawback matches exports to imports on 8-digit HTS within five years; USMCA utilization finds missed SPI claims; a scenario model re-prices landed cost.
6. **Deliverables** (`src/deliver/`, `app/`). Plain labels from `src/common/labels.py` (company names, four routes, issue phrases) on everything a reader sees, while the data keeps its codes. Static plotly summary and full report, Streamlit app, Power BI star schema, and docs rendered from templates with numbers from `outputs/metrics.json`, so this README cannot drift from the outputs.

## Limitations

- Synthetic data. Section 232 duties, IEEPA product carve-outs (energy, potash, Annex II, U.S. content), transshipment rates, FTZ entries and per-year MPF limits are not modeled (DECISIONS.md D013, D014).
- The CIT accrual date is unsettled; the rules use the deposit date (proxied by entry date), the most conservative choice. CAPE Phase 3 is sourced from law firm and broker alerts that cite CBP court declarations, not from a CSMS message (medium confidence).
- Refund interest under 19 U.S.C. 1505(c) is paid by CBP but not estimated here.
- Drawback. The substitution screen runs, but its dollar estimate is not reported above. This estimate is overstated and is kept out of the headline results. Every synthetic export goes to Canada or Mexico, and exporting substituted merchandise to a USMCA country does not count as an exportation for substitution drawback (19 U.S.C. 1313(j)(4)(A)). The correction (export destinations outside USMCA and the lesser-of rule) is scheduled with the drawback workbench.
- Refund routes reflect the rules as of 2026-11-22, and the rules have changed since. After certifying a class of IEEPA importers on 2026-10-08, the Court of International Trade on 2026-12-18 ordered CBP to reliquidate class members' entries liquidated more than 80 days ago once a CAPE declaration is accepted (Freestyle World, Slip Op. 26-156). CBP has 60 days to program CAPE and 30 more to announce it is ready, and the government reserved its appeal rights. The File protest and File at CIT routes predate that order and are not yet updated for it.
- Rules change. Every rule lives in `config/refund_rules.yaml` with its source, so an update is a config edit and a rerun.

## Repo map

| path | what |
|---|---|
| `config/` | `refund_rules.yaml` (recovery paths), `ieepa_synth_schedule.csv`, `synth.yaml`, `analytics.yaml` |
| `data/reference/` | IEEPA Chapter 99 table and notes, refund paths summary, HTS pull |
| `data/raw/` | cached API responses (offline fallback) |
| `src/` | `refdata`, `synth`, `warehouse`, `validation`, `analytics`, `deliver`, `azure_deploy` |
| `sql/duckdb/`, `sql/tsql/`, `sql/tsql_overrides/` | staging, marts, validation, triage and analytics SQL; T-SQL transpiles; hand-tuned T-SQL for Azure SQL |
| `app/` | Streamlit app (`main.py`, two pages in `app_pages/`) |
| `reports/` | one-screen summary and full static report |
| `deliverables/` | client memo, one-pager |
| `exports/powerbi/`, `handoff/` | star schema exports; Power BI, Alteryx and Power Automate build guides; deployed ADF definitions and a Fabric reference layout |
| `scripts/` | `azure_up.sh` (create and load the Azure deployment, idempotent), `azure_down.sh` (delete it) |
| `csharp/OriginCheck/` | validation check V03 in C# with LINQ |
| `docs/domain/` | customs primers (entry lifecycle, HTS and GRIs, Chapter 99, valuation, origin and USMCA, drawback, FTZ, export controls, IEEPA ruling) |
| `docs/learn/` | module walkthroughs, review questions, SQL katas |
| `exercises/classification/` | 20 classification exercises with GRI reasoning and CBP rulings |
| `docs/data_dictionary.md` | every table and field |
| `site/` | static site served by Cloudflare Pages, built from the two reports by `make site` |
| `DECISIONS.md`, `SOURCES.md`, `DATA_SOURCES.md`, `LICENSE` | decisions log, sources for every rule, data terms and attribution, MIT license |
