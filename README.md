# Tariff Refund Triage

**$79.2M of IEEPA duty is recoverable across three importers; $16.9M has a filing deadline within 90 days.**

> **All entry-level data is synthetic.** The three importers, their suppliers, parts, invoices and exports are fictional. HTS numbers, duty rates, Chapter 99 headings and refund rules are real, fetched from primary sources and listed in [SOURCES.md](SOURCES.md). Portfolio project, not legal advice, not affiliated with any firm. Analysis date: 2026-12-20.
>
> **Rules as of 2026-12-20.** Refund routes reflect the rules as of 2026-12-20, including the Court of International Trade's class relief order of 2026-12-18 (Freestyle World, Slip Op. 26-156). Importers without their own court case no longer need to sue for entries liquidated more than 80 days ago: CBP must reliquidate them once it opens CAPE Phase 3 to class members, which the order requires within about 90 days. The government reserved its appeal rights, so the earlier protest and court deadlines are kept on each entry as a fallback.

**Live site:** [tariff-refund-triage.pages.dev](https://tariff-refund-triage.pages.dev) (the one-screen summary and the full report, nothing to install). In the repo, the same pages are [reports/ieepa_refund_triage_report.html](reports/ieepa_refund_triage_report.html) (one screen: headline, three numbers, deadline chart, top 10 actions) and the [full report](reports/full_report.html).

This project takes ACE-style entry data, isolates IEEPA duty at line level, sorts every entry into a route (claim in CAPE now, wait for the CAPE class phase, or review the filing first, with protest and Court of International Trade filings kept as the fallback) and ranks the work by deadline, then dollars. It also screens for drawback, missed USMCA claims and data quality defects, and models tariff scenarios.

Built with Claude Code under my direction: I set the scope and rules, reviewed the sources and can explain every part. The reasoning behind each choice is in [DECISIONS.md](DECISIONS.md).

## Problem

On 2026-02-20 the Supreme Court held in *Learning Resources, Inc. v. Trump* that IEEPA does not authorize tariffs. CBP stopped collecting IEEPA duties for goods entered on or after 2026-02-24 and opened CAPE, a refund process in ACE. Which route an entry takes depends on its liquidation status and timing. CAPE accepts unliquidated entries and entries liquidated within the last 80 days. Past 80 days an importer first needed its own case at the Court of International Trade; since the class relief order of 2026-12-18, importers without a case are class members and wait for CBP to open CAPE to them. Liquidation did not stop, so every Friday more entries cross the 80-day line. An importer needs to know, entry by entry, how much IEEPA duty it paid, which route applies, what is due and what the fallback is.

## Results

| | |
|---|---|
| Entries / lines analysed | 10,139 / 50,009 (entered value $1.05B, total duty $190.5M) |
| IEEPA duty paid, all recoverable on paper | **$79.2M** on 3,808 entries, 42% of all duty |
| Deadline within 90 days | **$16.9M** (764 entries; $1.2M due within 7 days) |
| Held up by filing errors (entries with a data-quality flag) | $15.9M (876 entries) |
| Substitution drawback estimate (exports outside USMCA, non-IEEPA duty) | $2.0M |
| Duty overpaid on missed USMCA claims | $1.0M, of which $209K still inside the 1-year post-importation window |

**By route.** The detailed rules in `config/refund_rules.yaml` collapse to the routes a client acts on:

| Route | IEEPA duty | Entries | When it applies |
|---|---:|---:|---|
| Claim in CAPE | $49.5M | 2,095 | unliquidated, or liquidated within 80 days; includes $24.9M of CAPE Phase 3 for the importer with its own CIT case |
| Wait for CAPE class phase | $29.2M | 1,536 | liquidated more than 80 days ago, importer has no court case of its own; a class member under the 2026-12-18 order, claim opens when CBP gives notice |
| Review filing first | $505K | 177 | IEEPA duty line on an entry dated outside the IEEPA collection window (a filing error) |

**What the 2026-12-18 class order moved.** The order moved 1,536 entries ($29.2M of IEEPA duty) off the File protest and File at CIT routes: those importers no longer need to sue, and wait for CBP to open CAPE Phase 3 to class members. Same entries, same date, routed with and without the new rule (`outputs/refund_what_moved.csv`); total IEEPA duty is identical in both columns:

| Route | Before the order | With the order |
|---|---:|---:|
| Claim in CAPE | $49.5M (2,095 entries) | $49.5M (2,095 entries) |
| Wait for CAPE class phase | $0 (0 entries) | $29.2M (1,536 entries) |
| File protest | $10.0M (473 entries) | $0 (0 entries) |
| File at CIT | $19.2M (1,063 entries) | $0 (0 entries) |
| Review filing first | $505K (177 entries) | $505K (177 entries) |

The government reserved its appeal rights, so every class-route entry keeps its earlier route and deadline as a fallback (`fallback_route`, `fallback_deadline_date`): $11.4M on 617 entries would have a fallback deadline within 90 days if the order were stayed.

**Ranking.** The action list (`outputs/refund_action_list.csv`) ranks by deadline bucket first (due within 7 days, 8 to 30, 31 to 90, over 90, no deadline yet, deadline passed), then by IEEPA duty within each bucket. A $1K entry due tomorrow ranks above a $900K entry due in 15 days: missing a near deadline pushes an entry onto a slower, costlier route, while the larger refund still has time. $62.1M has no deadline yet (unliquidated entries and CAPE Phase 3).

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

The pipeline was deployed and run on Azure on 2026-11-23: raw files in ADLS Gen2, an Azure Data Factory pipeline (Copy, stored procedure, mapping data flow) using its managed identity, and the transpiled T-SQL executed in Azure SQL Database. Its results matched the local run of that date exactly (41 of 41 figures, `outputs/azure_reconciliation.csv`). That is a dated record: the data and rules have changed since, and the deployment was deleted before publication. Architecture, the pipeline run record, costs and a demo script are in [docs/azure_deployment.md](docs/azure_deployment.md).

## Method

1. **Reference data** (`src/refdata/`, `data/reference/`). HTSUS lines and general rates from the USITC HTS REST API; a 171-row table of every IEEPA Chapter 99 heading (9903.01 and 9903.02) with program, country scope, dates, rate and source, each heading checked against the live HTS; refund rules in `config/refund_rules.yaml`, each with a source URL and confidence.
2. **Synthetic data** (`src/synth/`). Seeded generator for three importers, about 50,000 lines from 2024-01 to 2026-06, shaped like ACE entry summary data (header, line, one tariff row per HTS number) plus ERP part master, invoices and exports. Chapter 99 lines follow the researched schedule, including stacking for China and the 15% all-in structure for the EU, Japan and Korea. Defects are injected with a ground-truth log.
3. **Warehouse** (`sql/duckdb/`). DuckDB `raw` to `staging` to `marts`. IEEPA duty is identified by joining the Chapter 99 number to the reference table, as with real ACE data. Every SQL file is transpiled to T-SQL in `sql/tsql/` with sqlglot (patched where SQL Server rejected the output, two hand-tuned files in `sql/tsql_overrides/`) and runs on Azure SQL.
4. **Validation** (`sql/duckdb/30_validation/`, `src/validation/`). Ten checks write one exception report each to `outputs/exceptions/`; rapidfuzz finds near-duplicate parts classified differently.
5. **Analytics** (`src/analytics/`). A rule engine applies the YAML recovery paths (first match wins), computes deadlines and ranks the action list (deadline bucket, then duty; mirrored in `sql/duckdb/40_analytics/03_refund_action_rank.sql`); drawback matches exports to imports on 8-digit HTS within five years; USMCA utilization finds missed SPI claims; a scenario model re-prices landed cost.
6. **Deliverables** (`src/deliver/`, `app/`). Plain labels from `src/common/labels.py` (company names, routes, issue phrases) on everything a reader sees, while the data keeps its codes. Static plotly summary and full report, Streamlit app, Power BI star schema, and docs rendered from templates with numbers from `outputs/metrics.json`, so this README cannot drift from the outputs.

## Limitations

- Synthetic data. Section 232 duties, IEEPA product carve-outs (energy, potash, Annex II, U.S. content), transshipment rates, FTZ entries and per-year MPF limits are not modeled (DECISIONS.md D013, D014).
- The class route is not open yet: CBP has about 90 days from 2026-12-18 to accept class members' declarations, and the government reserved its appeal rights. The fallback deadlines use the deposit date (proxied by entry date) for the two-year court limit, the most conservative choice, because the accrual date is unsettled.
- Refund interest under 19 U.S.C. 1505(c) is paid by CBP but not estimated here.
- Drawback. Substitution claims count only exports to countries outside USMCA: exporting substituted merchandise to Canada or Mexico does not count as an exportation for substitution drawback (19 U.S.C. 1313(j)(4)(A)). Direct identification claims on those exports, and the lesser-of limit, are not modeled. Counting every export would give $4.4M; leaving out the 1,613 of 2,726 export shipments that went to Canada or Mexico gives $2.0M.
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
