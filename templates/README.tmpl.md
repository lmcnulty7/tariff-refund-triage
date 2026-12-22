# Tariff Refund Triage

**{{headline_sentence}}**

> **All entry-level data is synthetic.** The three importers, their suppliers, parts, invoices and exports are fictional. HTS numbers, duty rates, Chapter 99 headings and refund rules are real, fetched from primary sources and listed in [SOURCES.md](SOURCES.md). Portfolio project, not legal advice, not affiliated with any firm. Analysis date: {{as_of}}.
>
> **Rules as of {{as_of}}.** {{rules_as_of_note}}

{{site_line}} In the repo, the same pages are [reports/index.html](reports/index.html) (home), [corrections due](reports/corrections_report.html), [drawback](reports/drawback_report.html), [2026 tariffs](reports/tariffs_2026_report.html) with the [Section 122 refund calendar](reports/s122_report.html), [IEEPA refunds](reports/ieepa_refund_triage_report.html) (headline, three numbers, top 10 actions, deadline chart) and the [full report](reports/full_report.html).

This project takes ACE-style entry data, isolates IEEPA duty at line level, sorts every entry into a route (claim in CAPE now, wait for the CAPE class phase, or review the filing first, with protest and Court of International Trade filings kept as the fallback) and ranks the work by deadline, then dollars. It then follows the same entries into the duties that apply after IEEPA (the Section 122 surcharge, two 2026 Section 301 actions and Section 232), prices every line from one rules file, and checks the filings against it. Every filing error it finds is routed to the correction that can still fix it (post summary correction, protest, USMCA claim or prior disclosure) with an owner and a deadline. It also builds a drawback claim ledger, screens for missed USMCA claims, and models tariff scenarios against today's stack.

Built with Claude Code under my direction: I set the scope and rules, reviewed the sources and can explain every part. The reasoning behind each choice is in [DECISIONS.md](DECISIONS.md).

## Problem

On 2026-02-20 the Supreme Court held in *Learning Resources, Inc. v. Trump* that IEEPA does not authorize tariffs. CBP stopped collecting IEEPA duties for goods entered on or after 2026-02-24 and opened CAPE, a refund process in ACE. Which route an entry takes depends on its liquidation status and timing. CAPE accepts unliquidated entries and entries liquidated within the last 80 days. Past 80 days an importer first needed its own case at the Court of International Trade; since the class relief order of 2026-12-18, importers without a case are class members and wait for CBP to open CAPE to them. Liquidation did not stop, so every Friday more entries cross the 80-day line. An importer needs to know, entry by entry, how much IEEPA duty it paid, which route applies, what is due and what the fallback is.

## Results

| | |
|---|---|
| Entries / lines analysed | {{entries}} / {{lines}} (entered value {{entered_value}}, total duty {{total_duty}}) |
| IEEPA duty paid, all recoverable on paper | **{{ieepa_total}}** on {{ieepa_entries}} entries, {{ieepa_share_of_duty}} of all duty |
| Deadline within 90 days | **{{urgent_90d}}** ({{urgent_90d_entries}} entries; {{due7_duty}} due within 7 days) |
| Held up by filing errors (entries with a data-quality flag) | {{dq_flagged}} ({{dq_flagged_entries}} entries) |
| Duty under the 2026 stack (Section 122, 2026 Section 301, Section 232) | {{stack_2026_total}}; four stacking checks flag {{stack_exceptions}} lines, {{stack_duty_not_owed}} at stake |
| Duty drawback claimable on re-exports (unused merchandise, non-IEEPA duty) | {{drawback}}: {{dbk_substitution}} by substitution, {{dbk_direct}} by direct identification; {{dbk_needs_records}} more needs inventory records |
| Section 122 duty in dispute (a calendar of dates, not a refund estimate) | {{s122_in_dispute}} on {{s122_in_dispute_entries}} entries; {{s122_liq30_entries}} liquidate within 30 days |
| Duty overpaid on missed USMCA claims | {{fta_overpaid}} of base duty, of which {{fta_recoverable}} still inside the 1-year post-importation window; the same lines paid {{fta_stack_avoidable}} of 2026 stack duty a claim would have avoided |

**By route.** The detailed rules in `config/refund_rules.yaml` collapse to the routes a client acts on:

| Route | IEEPA duty | Entries | When it applies |
|---|---:|---:|---|
| Claim in CAPE | {{route_cape_duty}} | {{route_cape_entries}} | unliquidated, or liquidated within 80 days; includes {{cape_p3_duty}} of CAPE Phase 3 for the importer with its own CIT case |
| Wait for CAPE class phase | {{route_class_duty}} | {{route_class_entries}} | liquidated more than 80 days ago, importer has no court case of its own; a class member under the 2026-12-18 order, claim opens when CBP gives notice |
| Review filing first | {{route_review_duty}} | {{route_review_entries}} | IEEPA duty line on an entry dated outside the IEEPA collection window (a filing error) |

**What the 2026-12-18 class order moved.** {{what_moved_sentence}} Same entries, same date, routed with and without the new rule (`outputs/refund_what_moved.csv`); total IEEPA duty is identical in both columns:

{{what_moved_table}}

The government reserved its appeal rights, so every class-route entry keeps its earlier route and deadline as a fallback (`fallback_route`, `fallback_deadline_date`): {{class_fallback_90d_duty}} on {{class_fallback_90d_entries}} entries would have a fallback deadline within 90 days if the order were stayed.

**The 2026 duty stack.** {{stack_sentence}} Every layer comes from one rules file, `config/tariff_stack.yaml` (dates, countries, rates, caps, exemptions, drawback eligibility, a source per rule), applied by one function. The rules and 32 worked examples are in [docs/domain/10_tariff_stack_2026.md](docs/domain/10_tariff_stack_2026.md).

{{duty_by_program_table}}

{{stack_checks_table}}

**Corrections due.** {{corr_headline_sentence}} Each of the {{corr_candidates}} correctable filing errors is priced (the line as filed against the line with that one field corrected, using the duty stack engine) and sent to the tool that can still fix it, with an owner and a last day. {{corr_closed_sentence}} IEEPA duty is not in these figures. The page is [reports/corrections_report.html](reports/corrections_report.html); the rules are `config/correction_rules.yaml` and [docs/domain/11_post_entry_corrections.md](docs/domain/11_post_entry_corrections.md).

{{corr_by_tool_table}}

{{corr_by_broker_table}}

**Drawback.** {{dbk_headline_sentence}} Every export shipment is placed on import lines in a claim ledger with two fields: the provision (unused merchandise, 19 U.S.C. 1313(j)) and the method (direct identification or substitution). {{drawback_bridge_sentence}} {{dbk_gaps_sentence}} The page is [reports/drawback_report.html](reports/drawback_report.html); the rules are `config/drawback_rules.yaml` and [docs/domain/06_drawback.md](docs/domain/06_drawback.md).

{{dbk_bridge_table}}

{{dbk_program_table}}

{{s122_drawback_split_sentence}}

**Section 122.** {{s122_headline_sentence}} This is a calendar, not a refund estimate. {{s122_status_note}} For each entry the list shows the last day to ask CBP to extend liquidation, the protest deadline, the two-year deadline for a court action, and how much of the duty is already on the drawback ledger ({{s122_drawback_alt}}). {{s122_outside_sentence}} {{s122_ieepa_sentence}} The page is [reports/s122_report.html](reports/s122_report.html); the rules are `config/s122_rules.yaml` and [docs/domain/12_section_122_refunds.md](docs/domain/12_section_122_refunds.md).

{{s122_by_step_table}}

{{s122_options_table}}

**Ranking.** The action list (`outputs/refund_action_list.csv`) ranks by deadline bucket first (due within 7 days, 8 to 30, 31 to 90, over 90, no deadline yet, deadline passed), then by IEEPA duty within each bucket. A $1K entry due tomorrow ranks above a $900K entry due in 15 days: missing a near deadline pushes an entry onto a slower, costlier route, while the larger refund still has time. {{no_deadline}} has no deadline yet (unliquidated entries and CAPE Phase 3).

**Data quality.** {{checks}} automated checks caught {{pooled_recall}} of the {{planted_defects}} planted filing errors with {{pooled_precision}} precision ({{exceptions_total}} exceptions in all). Per check, scored against the generator's ground-truth defect log (mean precision {{macro_precision}}, mean recall {{macro_recall}}):

{{scorecard_table}}

The misses are deliberate hard cases. Undervaluation of 1 to 2 percent sits inside the 2 percent tolerance of the invoice value check, and near-duplicate parts whose model code was re-keyed with a hyphen defeat the near-duplicate check. Fuzzy description matching alone would flag {{fuzzy_only_pairs}} pairs at {{fuzzy_only_precision}} precision; requiring the model codes to agree raises precision to 1.0. The residual false positives are duplicate lines that copy another defect. Because the checks and the generator share one rule set, these scores measure whether the checks are implemented correctly, not how they would perform on real client data.

The client memo is in [deliverables/client_memo.md](deliverables/client_memo.md).

## How to run

```bash
make all      # venv, reference pulls, synthetic data, warehouse, validations, analytics, T-SQL, deliverables, lint, tests
make app      # Streamlit app: "Action list" (default) and "Supporting analysis" (data quality, drawback, USMCA, scenarios)
make report   # rebuild reports/: the home page, the topic pages and full_report.html
make site     # rebuild site/ (the same pages with web links, plus the list downloads) for Cloudflare Pages
make csharp   # check V03 in C# with LINQ (part of make all; skipped with a message if .NET is not in ./.dotnet)
```

Requires Python 3.11+. `make all` creates `.venv` (with `uv` when available) and works offline from the committed USITC caches in `data/raw/`. The trade-flow context table (UN Comtrade, or Census when `CENSUS_API_KEY` is set) is fetched live and not committed; nothing downstream depends on it. Data terms and attribution are in [DATA_SOURCES.md](DATA_SOURCES.md).

## Azure deployment

The pipeline was deployed and run on Azure on 2026-11-23: raw files in ADLS Gen2, an Azure Data Factory pipeline (Copy, stored procedure, mapping data flow) using its managed identity, and the transpiled T-SQL executed in Azure SQL Database. Its results matched the local run of that date exactly (41 of 41 figures, `outputs/azure_reconciliation.csv`). That is a dated record: the data and rules have changed since, and the deployment was deleted before publication. Architecture, the pipeline run record, costs and a demo script are in [docs/azure_deployment.md](docs/azure_deployment.md).

## Method

1. **Reference data** (`src/refdata/`, `data/reference/`). HTSUS lines and general rates from the USITC HTS REST API; a 171-row table of every IEEPA Chapter 99 heading (9903.01 and 9903.02) with program, country scope, dates, rate and source, each heading checked against the live HTS; refund rules in `config/refund_rules.yaml`, each with a source URL and confidence.
2. **Synthetic data** (`src/synth/`). Seeded generator for three importers, {{lines}} lines from {{data_start}} to {{data_end}}, shaped like ACE entry summary data (header, line, one tariff row per HTS number) plus ERP part master, invoices and exports. Chapter 99 rows come from the duty stack engine (`src/common/tariff_stack.py`): IEEPA with stacking for China and the 15% all-in structure for the EU, Japan and Korea, then Section 122, Section 301 and Section 232 with their exemption and cap headings. The first date range (to 2026-06) is fixed: later months are appended on a separate random stream, and a test compares the original entries with a recorded fingerprint. Defects are injected with a ground-truth log.
3. **Warehouse** (`sql/duckdb/`). DuckDB `raw` to `staging` to `marts`. IEEPA duty is identified by joining the Chapter 99 number to the reference table, as with real ACE data. Every SQL file is transpiled to T-SQL in `sql/tsql/` with sqlglot (patched where SQL Server rejected the output, two hand-tuned files in `sql/tsql_overrides/`) and runs on Azure SQL.
4. **Validation** (`sql/duckdb/30_validation/`, `src/validation/`). {{checks}} checks write one exception report each to `outputs/exceptions/`; rapidfuzz finds near-duplicate parts classified differently; four checks compare filings with the 2026 duty stack.
5. **Analytics** (`src/analytics/`). A rule engine applies the YAML recovery paths (first match wins), computes deadlines and ranks the action list (deadline bucket, then duty; mirrored in `sql/duckdb/40_analytics/03_refund_action_rank.sql`); a drawback ledger (`src/analytics/drawback.py`) places each export shipment on import lines by direct identification or substitution under `config/drawback_rules.yaml`; USMCA utilization finds missed SPI claims; a scenario model re-prices landed cost against the duty stack in force on the analysis date; a Section 122 calendar (`src/analytics/s122_calendar.py`) lists the dates that keep a refund possible; a correction router (`src/analytics/corrections.py`) prices each filing error and picks the tool, owner and last day from `config/correction_rules.yaml`.
6. **Deliverables** (`src/deliver/`, `app/`). Plain labels from `src/common/labels.py` (company names, routes, issue phrases) on everything a reader sees, while the data keeps its codes. Static plotly summary and full report, Streamlit app, Power BI star schema, and docs rendered from templates with numbers from `outputs/metrics.json`, so this README cannot drift from the outputs.

## Limitations

- Synthetic data. Section 232 is modeled only from 2026-02-24 (auto parts) and 2026-04-06 (steel and aluminum articles), so 2025 entries carry IEEPA duty on goods that were Section 232 goods then. IEEPA product carve-outs (energy, potash, Annex II, U.S. content), transshipment rates, FTZ entries, use-based exemptions and per-year MPF limits are not modeled (DECISIONS.md D013, D014, D064, D076, D077).
- The 2026 duty stack was verified against the CBP messages and Federal Register documents that announce each heading, not against the live HTS, because the USITC API refused requests on 2026-12-20 (D074). The China Section 301 duty is assigned by HTS chapter. Stacking the forced-labor duty on the China and Brazil Section 301 duties is medium confidence.
- The class route is not open yet: CBP has about 90 days from 2026-12-18 to accept class members' declarations, and the government reserved its appeal rights. The fallback deadlines use the deposit date (proxied by entry date) for the two-year court limit, the most conservative choice, because the accrual date is unsettled.
- Refund interest under 19 U.S.C. 1505(c) is paid by CBP but not estimated here.
- Corrections. Entry date stands in for the date of importation, every entry is treated as paid, and prior disclosure carries no deadline. Rejected or reverted PSCs, reason codes, reconciliation entries and suspended AD/CVD entries are not modeled; the two brokers of an importer share its entry-number prefix.
- Drawback. {{drawback_note}} {{dbk_limits_note}}
- Section 122. {{s122_limits_note}}
- Rules change. Every rule lives in `config/refund_rules.yaml` with its source, so an update is a config edit and a rerun.

## Repo map

| path | what |
|---|---|
| `config/` | `refund_rules.yaml` (recovery paths), `tariff_stack.yaml` (the 2026 duty stack), `correction_rules.yaml` (PSC, protest, 1520(d), prior disclosure), `drawback_rules.yaml` (provision, methods, limits, windows), `s122_rules.yaml` (Section 122 litigation status and options), `ieepa_synth_schedule.csv`, `synth.yaml`, `analytics.yaml`, `site.yaml` |
| `data/reference/` | IEEPA Chapter 99 table and notes, refund paths summary, HTS pull, duty stack headings (`stack_ch99.csv`) and product scope (`stack_scope.csv`) |
| `data/raw/` | cached API responses (offline fallback); `tariff_stack/` holds the CBP messages, product lists and Federal Register texts behind the duty stack |
| `src/` | `refdata`, `synth`, `warehouse`, `validation`, `analytics`, `deliver`, `azure_deploy` |
| `sql/duckdb/`, `sql/tsql/`, `sql/tsql_overrides/` | staging, marts, validation, triage and analytics SQL; T-SQL transpiles; hand-tuned T-SQL for Azure SQL |
| `app/` | Streamlit app (`main.py`, two pages in `app_pages/`) |
| `reports/` | home page, corrections due, drawback, 2026 tariffs, the Section 122 calendar, IEEPA refunds, and the full static report |
| `deliverables/` | client memo, one-pager |
| `exports/powerbi/`, `handoff/` | star schema exports; Power BI, Alteryx and Power Automate build guides; deployed ADF definitions and a Fabric reference layout |
| `scripts/` | `azure_up.sh` (create and load the Azure deployment, idempotent), `azure_down.sh` (delete it) |
| `csharp/OriginCheck/` | validation check V03 in C# with LINQ |
| `docs/domain/` | customs primers (entry lifecycle, HTS and GRIs, Chapter 99, valuation, origin and USMCA, drawback, FTZ, export controls, IEEPA ruling, the 2026 tariff stack) |
| `docs/learn/` | module walkthroughs, review questions, SQL katas |
| `exercises/classification/` | 20 classification exercises with GRI reasoning and CBP rulings |
| `docs/data_dictionary.md` | every table and field |
| `site/` | static site served by Cloudflare Pages, built from the reports by `make site`; `site/data/` holds the lists the pages offer as CSV downloads |
| `DECISIONS.md`, `SOURCES.md`, `DATA_SOURCES.md`, `LICENSE` | decisions log, sources for every rule, data terms and attribution, MIT license |
