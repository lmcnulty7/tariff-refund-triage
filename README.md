# Tariff Refund Triage

**$79.2M of IEEPA duty is recoverable across three importers; $16.9M has a filing deadline within 90 days.**

> **All entry-level data is synthetic.** The three importers, their suppliers, parts, invoices and exports are fictional. HTS numbers, duty rates, Chapter 99 headings and refund rules are real, fetched from primary sources and listed in [SOURCES.md](SOURCES.md). Portfolio project, not legal advice, not affiliated with any firm. Analysis date: 2026-12-20.
>
> **Rules as of 2026-12-20.** Refund routes reflect the rules as of 2026-12-20, including the Court of International Trade's class relief order of 2026-12-18 (Freestyle World, Slip Op. 26-156). Importers without their own court case no longer need to sue for entries liquidated more than 80 days ago: CBP must reliquidate them once it opens CAPE Phase 3 to class members, which the order requires within about 90 days. The government reserved its appeal rights, so the earlier protest and court deadlines are kept on each entry as a fallback.

**Live site:** [tariff-refund-triage.pages.dev](https://tariff-refund-triage.pages.dev) (nothing to install). The home page says what the project does and links one page per question: [corrections](https://tariff-refund-triage.pages.dev/corrections.html), [drawback](https://tariff-refund-triage.pages.dev/drawback.html), [2026 tariffs](https://tariff-refund-triage.pages.dev/tariffs-2026.html), [IEEPA refunds](https://tariff-refund-triage.pages.dev/ieepa.html), and the [full report](https://tariff-refund-triage.pages.dev/full_report.html). The [Section 122 refund calendar](https://tariff-refund-triage.pages.dev/section122.html) sits under 2026 tariffs. Every list on a page is a CSV download. In the repo, the same pages are [reports/index.html](reports/index.html) (home), [corrections due](reports/corrections_report.html), [drawback](reports/drawback_report.html), [2026 tariffs](reports/tariffs_2026_report.html) with the [Section 122 refund calendar](reports/s122_report.html), [IEEPA refunds](reports/ieepa_refund_triage_report.html) (headline, three numbers, top 10 actions, deadline chart) and the [full report](reports/full_report.html).

This project takes ACE-style entry data, isolates IEEPA duty at line level, sorts every entry into a route (claim in CAPE now, wait for the CAPE class phase, or review the filing first, with protest and Court of International Trade filings kept as the fallback) and ranks the work by deadline, then dollars. It then follows the same entries into the duties that apply after IEEPA (the Section 122 surcharge, two 2026 Section 301 actions and Section 232), prices every line from one rules file, and checks the filings against it. Every filing error it finds is routed to the correction that can still fix it (post summary correction, protest, USMCA claim or prior disclosure) with an owner and a deadline. It also builds a drawback claim ledger, screens for missed USMCA claims, and models tariff scenarios against today's stack.

Built with Claude Code under my direction: I set the scope and rules, reviewed the sources and can explain every part. The reasoning behind each choice is in [DECISIONS.md](DECISIONS.md).

## Problem

On 2026-02-20 the Supreme Court held in *Learning Resources, Inc. v. Trump* that IEEPA does not authorize tariffs. CBP stopped collecting IEEPA duties for goods entered on or after 2026-02-24 and opened CAPE, a refund process in ACE. Which route an entry takes depends on its liquidation status and timing. CAPE accepts unliquidated entries and entries liquidated within the last 80 days. Past 80 days an importer first needed its own case at the Court of International Trade; since the class relief order of 2026-12-18, importers without a case are class members and wait for CBP to open CAPE to them. Liquidation did not stop, so every Friday more entries cross the 80-day line. An importer needs to know, entry by entry, how much IEEPA duty it paid, which route applies, what is due and what the fallback is.

## Results

| | |
|---|---|
| Entries / lines analysed | 11,994 / 59,252 (entered value $1.24B, total duty $258.5M) |
| IEEPA duty paid, all recoverable on paper | **$79.2M** on 3,808 entries, 31% of all duty |
| Deadline within 90 days | **$16.9M** (764 entries; $1.2M due within 7 days) |
| Held up by filing errors (entries with a data-quality flag) | $15.9M (876 entries) |
| Duty under the 2026 stack (Section 122, 2026 Section 301, Section 232) | $46.6M; four stacking checks flag 231 lines, $458K at stake |
| Duty drawback claimable on re-exports (unused merchandise, non-IEEPA duty) | $2.3M: $1.7M by substitution, $555K by direct identification; $188K more needs inventory records |
| Section 122 duty in dispute (a calendar of dates, not a refund estimate) | $9.9M on 1,214 entries; 119 liquidate within 30 days |
| Duty overpaid on missed USMCA claims | $1.2M of base duty, of which $402K still inside the 1-year post-importation window; the same lines paid $926K of 2026 stack duty a claim would have avoided |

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

**The 2026 duty stack.** From 2026-02-24, when IEEPA collection ended, the same importers paid $46.6M under the 2026 duty stack: the Section 122 surcharge ($10.1M), the two 2026 Section 301 actions ($10.5M and $1.1M) and Section 232 on auto parts and metals ($12.2M and $12.8M). Four stacking checks found 231 lines carrying $458K of duty that was not owed or not filed. Every layer comes from one rules file, `config/tariff_stack.yaml` (dates, countries, rates, caps, exemptions, drawback eligibility, a source per rule), applied by one function. The rules and 32 worked examples are in [docs/domain/10_tariff_stack_2026.md](docs/domain/10_tariff_stack_2026.md).

| Program | Duty | Share |
|---|---:|---:|
| Column 1 (base) duty | $54.3M | 21% |
| Section 301, China | $78.4M | 30% |
| IEEPA (ended 2026-02-23) | $79.2M | 31% |
| Section 122 surcharge (2026-02-24 to 2026-07-23) | $10.1M | 4% |
| Section 301, forced labor (from 2026-07-24) | $10.5M | 4% |
| Section 301, Brazil (from 2026-07-22) | $1.1M | 0% |
| Section 232, auto parts (modeled from 2026-02-24) | $12.2M | 5% |
| Section 232, steel and aluminum articles (from 2026-04-06) | $12.8M | 5% |

| Check | Lines | Duty at stake |
|---|---:|---:|
| Section 232 goods also charged Section 301 | 60 | $127K |
| Section 122 duty outside its dates | 107 | $202K |
| Section 301 cap not applied | 22 | $30K |
| Section 301 duty line missing | 42 | $99K |

**Corrections due.** $1.78M of overpaid duty can still be recovered and $1.85M of underpaid duty still has to be put right, on 1,662 entry lines. Another 514 lines need a correction that changes no duty, and 1,193 can no longer be corrected on the entry and are fixed at source. 153 lines have a filing deadline within 30 days, 109 of them with duty at stake. Each of the 4,596 correctable filing errors is priced (the line as filed against the line with that one field corrected, using the duty stack engine) and sent to the tool that can still fix it, with an owner and a last day. $1.70M of overpaid duty on 1,227 lines can no longer be recovered: the entries liquidated more than 180 days ago, or the one-year USMCA claim period has ended. IEEPA duty is not in these figures. The page is [reports/corrections_report.html](reports/corrections_report.html); the rules are `config/correction_rules.yaml` and [docs/domain/11_post_entry_corrections.md](docs/domain/11_post_entry_corrections.md).

| Tool | Lines | Overpaid, to recover | Underpaid, owed | Earliest deadline |
|---|---:|---:|---:|---|
| Post summary correction | 1,078 | $1.0M | $915K | 2026-12-20 |
| Extension request, then PSC | 33 | $54K | $0 | 2026-12-24 |
| Protest | 117 | $268K | $0 | 2026-12-23 |
| Post-importation USMCA claim | 492 | $401K | $0 | 2026-12-23 |
| Prior disclosure | 456 | $0 | $926K | none |
| Fix at source | 1,193 | $0 | $0 | none |
| Closed | 1,227 | $1.7M | $0 | none |

| Broker (fictional) | Open candidates | PSC lines | Overpaid | Underpaid | Due within 30 days |
|---|---:|---:|---:|---:|---:|
| Quillfeather Border Brokerage | 843 | 162 | $357K | $67K | 45 |
| Marrowstone Ocean Brokerage | 569 | 213 | $310K | $675K | 18 |
| Copperline Border Services | 144 | 32 | $24K | $2K | 7 |
| Brightwater Quay Brokerage | 1,019 | 382 | $433K | $734K | 47 |
| Larkhaven Border Brokerage | 179 | 50 | $224K | $13K | 9 |
| Tamsin Vale Customs Brokers | 615 | 239 | $432K | $352K | 27 |

**Drawback.** $2.3M of duty drawback is claimable on re-exported goods: $1.7M by substitution on exports outside Canada and Mexico and $555K by direct identification of lot-traced shipments to Canada and Mexico. Another $188K needs inventory records first. Every export shipment is placed on import lines in a claim ledger with two fields: the provision (unused merchandise, 19 U.S.C. 1313(j)) and the method (direct identification or substitution). The first published estimate was $2.2M: the lesser-of limit takes off $518K, designating by recoverable duty instead of duty paid adds $24K, the no-split rule takes off $3K, and direct identification of lot-traced shipments to Canada and Mexico adds $555K, which gives $2.3M. $766K of it sits on 476 entries that still have an IEEPA refund to claim, which CBP wants filed in CAPE first, and $177K on lines with an open correction. The page is [reports/drawback_report.html](reports/drawback_report.html); the rules are `config/drawback_rules.yaml` and [docs/domain/06_drawback.md](docs/domain/06_drawback.md).

| Step | Claimable drawback | Change |
|---|---:|---:|
| First published estimate: substitution, highest duty paid first, no limit | $2.25M |  |
| Lesser-of limit: duty on the exported article caps the refund | $1.73M | -$518K |
| Designation by highest recoverable duty instead of highest duty paid | $1.75M | +$24K |
| No-split rule: lines used for direct identification are closed to substitution | $1.75M | -$3K |
| Direct identification of lot-traced shipments to Canada and Mexico | $2.30M | +$555K |

| Duty program | Substitution | Direct identification | Needs inventory records |
|---|---:|---:|---:|
| Section 301, China | $1.4M | $415K | $149K |
| Column 1 duty | $176K | $124K | $39K |
| Section 122 | $94K | $11K | $0 |
| Section 301, forced labor | $74K | $6K | $0 |
| Section 301, Brazil | $22K | $0 | $0 |

The drawback ledger holds $105K of Section 122 duty in claimable designations: $89K is duty in dispute, and $16K sits on entries charged outside the surcharge's dates, a filing error to correct before any claim (those designations carry the open-correction flag).

**Section 122.** $9.9M of Section 122 duty on 1,214 entries is in dispute and none of it has liquidated yet: the first is scheduled for 2027-01-01, and 119 entries ($863K) liquidate within 30 days. This is a calendar, not a refund estimate. Where Section 122 refunds stand, from the court documents read on 2026-12-21: the Court of International Trade held the surcharge unlawful on 2026-05-07, but ordered refunds for three importers only, and the Federal Circuit stayed that judgment on 2026-06-11 while it hears the appeal. No refund process exists for any other importer. The dates below show what can still be done to keep a possible refund alive. They do not mean a refund is due. For each entry the list shows the last day to ask CBP to extend liquidation, the protest deadline, the two-year deadline for a court action, and how much of the duty is already on the drawback ledger ($89K). A further $202K on 100 entries was charged outside the surcharge's dates. That is a filing error, never owed, and the correction router already lists it. 108 of the entries in dispute also carry IEEPA duty. All of them are on the "Review filing first" route, not a ready CAPE claim: the IEEPA period ended the day before the surcharge began, so IEEPA duty on an entry that owes the surcharge was filed outside its dates. If a CAPE declaration for one is accepted, CBP sets liquidation 45 days out, which pulls the dates on its row forward. The page is [reports/s122_report.html](reports/s122_report.html); the rules are `config/s122_rules.yaml` and [docs/domain/12_section_122_refunds.md](docs/domain/12_section_122_refunds.md).

| Entry state | Next step | Entries | Section 122 duty | Earliest date |
|---|---|---:|---:|---|
| Not liquidated | Ask CBP to extend liquidation | 1,156 | $9.4M | 2026-12-31 |
| Liquidation extended | Ask CBP to extend liquidation | 58 | $509K | 2027-12-30 |
| Charged outside the window | Correct the filing | 100 | $202K | 2026-12-24 |

| Option | Who acts | By when | Confidence it works |
|---|---|---|---|
| Ask CBP to extend liquidation | Importer (the broker files the request) | the day before the scheduled liquidation date | medium |
| File a protective protest | Broker or counsel | 180 days after liquidation | low |
| Court action | Importer with counsel | two years after the duty was deposited | medium |
| Drawback instead | Importer | five years after import | high |

**Ranking.** The action list (`outputs/refund_action_list.csv`) ranks by deadline bucket first (due within 7 days, 8 to 30, 31 to 90, over 90, no deadline yet, deadline passed), then by IEEPA duty within each bucket. A $1K entry due tomorrow ranks above a $900K entry due in 15 days: missing a near deadline pushes an entry onto a slower, costlier route, while the larger refund still has time. $62.1M has no deadline yet (unliquidated entries and CAPE Phase 3).

**Data quality.** 14 automated checks caught 97.8% of the 5,197 planted filing errors with 99.4% precision (5,457 exceptions in all). Per check, scored against the generator's ground-truth defect log (mean precision 0.993, mean recall 0.966):

| check | flagged | planted | caught | precision | recall |
|---|---:|---:|---:|---:|---:|
| part filed under several HTS codes | 677 | 674 | 674 | 0.996 | 1.000 |
| manufacturer ID missing | 572 | 570 | 570 | 0.997 | 1.000 |
| origin differs from part master | 782 | 776 | 776 | 0.992 | 1.000 |
| duplicate line | 348 | 348 | 348 | 1.000 | 1.000 |
| value does not match invoice | 592 | 696 | 586 | 0.990 | 0.842 |
| IEEPA duty line missing | 179 | 179 | 179 | 1.000 | 1.000 |
| IEEPA duty outside its dates | 324 | 322 | 322 | 0.994 | 1.000 |
| USMCA claim not made | 1,394 | 1,385 | 1,385 | 0.994 | 1.000 |
| near-duplicate part numbers | 13 | 18 | 13 | 1.000 | 0.722 |
| Section 232 goods also charged Section 301 | 60 | 60 | 60 | 1.000 | 1.000 |
| Section 122 duty outside its dates | 107 | 107 | 107 | 1.000 | 1.000 |
| Section 301 cap not applied | 22 | 22 | 22 | 1.000 | 1.000 |
| Section 301 duty line missing | 42 | 40 | 40 | 0.952 | 1.000 |

The misses are deliberate hard cases. Undervaluation of 1 to 2 percent sits inside the 2 percent tolerance of the invoice value check, and near-duplicate parts whose model code was re-keyed with a hyphen defeat the near-duplicate check. Fuzzy description matching alone would flag 50 pairs at 0.36 precision; requiring the model codes to agree raises precision to 1.0. The residual false positives are duplicate lines that copy another defect. Because the checks and the generator share one rule set, these scores measure whether the checks are implemented correctly, not how they would perform on real client data.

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
2. **Synthetic data** (`src/synth/`). Seeded generator for three importers, 59,252 lines from 2024-01 to 2026-12-18, shaped like ACE entry summary data (header, line, one tariff row per HTS number) plus ERP part master, invoices and exports. Chapter 99 rows come from the duty stack engine (`src/common/tariff_stack.py`): IEEPA with stacking for China and the 15% all-in structure for the EU, Japan and Korea, then Section 122, Section 301 and Section 232 with their exemption and cap headings. The first date range (to 2026-06) is fixed: later months are appended on a separate random stream, and a test compares the original entries with a recorded fingerprint. Defects are injected with a ground-truth log.
3. **Warehouse** (`sql/duckdb/`). DuckDB `raw` to `staging` to `marts`. IEEPA duty is identified by joining the Chapter 99 number to the reference table, as with real ACE data. Every SQL file is transpiled to T-SQL in `sql/tsql/` with sqlglot (patched where SQL Server rejected the output, two hand-tuned files in `sql/tsql_overrides/`) and runs on Azure SQL.
4. **Validation** (`sql/duckdb/30_validation/`, `src/validation/`). 14 checks write one exception report each to `outputs/exceptions/`; rapidfuzz finds near-duplicate parts classified differently; four checks compare filings with the 2026 duty stack.
5. **Analytics** (`src/analytics/`). A rule engine applies the YAML recovery paths (first match wins), computes deadlines and ranks the action list (deadline bucket, then duty; mirrored in `sql/duckdb/40_analytics/03_refund_action_rank.sql`); a drawback ledger (`src/analytics/drawback.py`) places each export shipment on import lines by direct identification or substitution under `config/drawback_rules.yaml`; USMCA utilization finds missed SPI claims; a scenario model re-prices landed cost against the duty stack in force on the analysis date; a Section 122 calendar (`src/analytics/s122_calendar.py`) lists the dates that keep a refund possible; a correction router (`src/analytics/corrections.py`) prices each filing error and picks the tool, owner and last day from `config/correction_rules.yaml`.
6. **Deliverables** (`src/deliver/`, `app/`). Plain labels from `src/common/labels.py` (company names, routes, issue phrases) on everything a reader sees, while the data keeps its codes. Static plotly summary and full report, Streamlit app, Power BI star schema, and docs rendered from templates with numbers from `outputs/metrics.json`, so this README cannot drift from the outputs.

## Limitations

- Synthetic data. Section 232 is modeled only from 2026-02-24 (auto parts) and 2026-04-06 (steel and aluminum articles), so 2025 entries carry IEEPA duty on goods that were Section 232 goods then. IEEPA product carve-outs (energy, potash, Annex II, U.S. content), transshipment rates, FTZ entries, use-based exemptions and per-year MPF limits are not modeled (DECISIONS.md D013, D014, D064, D076, D077).
- The 2026 duty stack was verified against the CBP messages and Federal Register documents that announce each heading, not against the live HTS, because the USITC API refused requests on 2026-12-20 (D074). The China Section 301 duty is assigned by HTS chapter. Stacking the forced-labor duty on the China and Brazil Section 301 duties is medium confidence.
- The class route is not open yet: CBP has about 90 days from 2026-12-18 to accept class members' declarations, and the government reserved its appeal rights. The fallback deadlines use the deposit date (proxied by entry date) for the two-year court limit, the most conservative choice, because the accrual date is unsettled.
- Refund interest under 19 U.S.C. 1505(c) is paid by CBP but not estimated here.
- Corrections. Entry date stands in for the date of importation, every entry is treated as paid, and prior disclosure carries no deadline. Rejected or reverted PSCs, reason codes, reconciliation entries and suspended AD/CVD entries are not modeled; the two brokers of an importer share its entry-number prefix.
- Drawback. Unused merchandise drawback (19 U.S.C. 1313(j)), 99% of eligible duty. Exports outside Canada and Mexico are claimed by substitution on the 8-digit HTS, limited to the lesser of the duty paid on the import (averaged per unit over the entry line) and the duty the exported article would pay if imported. Exports to Canada and Mexico cannot be claimed by substitution (19 U.S.C. 1313(j)(4)(A)); they are claimed by direct identification of the import lot, in full when exported in the same condition (19 CFR 182.45(b)). Shipments with no lot reference are sized by first-in first-out and kept out of the claimable figure. IEEPA and Section 232 duty are excluded. The same part number exported is taken to mean unused and in the same condition; entry date stands in for the date of importation; merchandise processing fee and taxes are left out; the exported-article side of the limit follows the wording of CBP's FAQ (medium confidence); first-in first-out sizing has no domestic withdrawals to work with; manufacturing drawback and claim history are not modeled.
- Section 122. Scheduled liquidation dates are synthetic; the court-action clock starts at entry date, the conservative reading; interest on a refund is not estimated; the calendar does not predict the appeal or the proposed class action; no filing history is modeled.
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
