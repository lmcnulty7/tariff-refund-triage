# 00 Overview: how the whole project fits together

## What this module does

- One command (`make all`) rebuilds everything: reference pulls, synthetic entry data, a DuckDB warehouse, 14 validation checks, the analytics (refund triage, correction router, drawback ledger, Section 122 refund deadlines, USMCA utilization, scenarios), deliverables, the C# check, lint and tests.
- Data flows one way: `data/raw` caches and `data/synthetic` parquet, then `ref` and `raw` schemas, then `staging`, then `marts`, then `outputs/`, then rendered docs, the report, the app and the Power BI exports.
- All entry-level data is synthetic (three fictional importers). HTS numbers, Chapter 99 headings, rates and refund rules are real and sourced in `SOURCES.md`.

## The `make all` chain, in order

`Makefile:17` defines `all: env fetch synth warehouse validate analytics transpile deliverables csharp lint test`. Each target is one Python module run with `PYTHONPATH=src:.` (`Makefile:13`), so imports read `from common.paths import ...` without installing a package (DECISIONS.md D004).

| # | target | module | reads | writes |
|---|---|---|---|---|
| 1 | `env` | pip or uv | `requirements.txt` | `.venv/` |
| 2 | `fetch` | `refdata.fetch_all` | USITC HTS API, UN Comtrade (or Census with a key), cache in `data/raw/` | `data/reference/hts_reference.csv`, `us_imports_by_chapter_country.csv`, `ieepa_ch99_verification.csv` |
| 3 | `synth` | `synth.generate` | `config/synth.yaml`, `config/ieepa_synth_schedule.csv`, `hts_reference.csv` | `data/synthetic/*.parquet` (8 tables incl. `defect_log`) |
| 4 | `warehouse` | `warehouse.build` | parquet, reference CSVs, `refund_rules.yaml` | `data/warehouse.duckdb` schemas `raw`, `ref`, `staging`, `marts` |
| 5 | `validate` | `validation.run` | `marts`, `raw.defect_log` | `marts.dq_exceptions`, `outputs/exceptions/*.csv`, `outputs/dq_scorecard.csv`, `outputs/validation_summary.json` |
| 6 | `analytics` | `analytics.run` | `marts`, both YAML configs | `marts.refund_triage` and 10 other tables, `outputs/*.csv`, `outputs/analytics_metrics.json` |
| 7 | `transpile` | `warehouse.transpile` | `sql/duckdb/**` | `sql/tsql/**` |
| 8 | `deliverables` | `deliver.report`, `deliver.powerbi_export`, `deliver.render_docs`, `deliver.site` | outputs, warehouse, `templates/` | report HTML, `exports/powerbi/`, README, memo, one-pager, handoff guides, `SOURCES.md`, `site/` |
| 9 | `lint`, `test` | ruff, pytest | `src`, `app`, `tests` | pass or fail |

Order matters in three places. `validate` must run before `analytics` because `analytics/run.py:33` reads `marts.dq_exceptions` to attach review flags to each refund entry. `exports` must run before `docs` because the build guides quote `exports/powerbi/expected_totals.json`. `make deliverables` is `report exports docs site` in that order (`Makefile:56`).

## How data moves through the layers

```
USITC HTS API ----> data/raw/hts/*.json ----> data/reference/hts_reference.csv ---.
researched table -> data/reference/ieepa_ch99.csv ----------------------------------+--> ref.*
config/*.yaml, ieepa_synth_schedule.csv ---------------------------------------------'
synth.generate ---> data/synthetic/*.parquet ---> raw.*  (loaded as-is)
raw.* + ref.* ----> staging.stg_*   (types cast, blanks to NULL, IEEPA flag by join)
staging.* --------> marts.dim_*, fct_entry_tariff, fct_entry_line, fct_entry
marts.* ----------> marts.dq_exceptions (SQL checks + rapidfuzz)  -> outputs/exceptions/
marts.* ----------> refund_triage, drawback, fta, scenario (Python) -> outputs/*.csv, metrics.json
outputs/ ---------> templates/*.tmpl.md -> README.md, deliverables/, handoff/
marts.* ----------> exports/powerbi/ (star schema), reports/*.html, app/
```

Two rules hold the design together:

1. **Python loads, SQL transforms.** `warehouse/build.py` only reads files into `raw` and `ref`; every staging, mart and validation step is a `.sql` file, so `warehouse/transpile.py` can turn all of it into T-SQL for SQL Server or Fabric (D019).
2. **Numbers in prose are never typed by hand.** README, memo, one-pager and guides are rendered from `templates/` with values from `outputs/metrics.json` (D005, D029), and `tests/test_deliverables.py` checks that README numbers match.

## Key numbers to remember (as of 2026-12-20)

11,994 entries, 59,252 lines from 2024-01 to 2026-12-18, $1.24B entered value, $258.5M total duty. IEEPA duty $79.2M on 3,808 entries (15,458 lines), 31% of all duty. By route: Claim in CAPE $49.5M (2,095 entries; of which CAPE now $24.6M on 1,137 and CAPE Phase 3 for the importer with its own case $24.9M on 958), Wait for CAPE class phase $29.2M (1,536), Review filing first $505K (177). Deadline within 90 days (open deadlines only) $16.9M on 764 entries, $1.2M of it due within 7 days; no deadline yet $62.1M. Held up by filing errors $15.9M on 876 entries. 5,457 exceptions; 14 checks caught 97.8% of planted errors with 99.4% precision (mean per-check precision 0.993, recall 0.966). Drawback $2.3M claimable: $1.7M by substitution on exports outside Canada and Mexico and $555K by direct identification of lot-traced shipments to Canada and Mexico; $188K more needs inventory records, and the lesser-of limit holds back $366K.

The 2026 duty stack: $46.6M in all. Section 122 $10.1M, forced-labor Section 301 $10.5M, Brazil Section 301 $1.1M, Section 232 auto parts $12.2M and metals $12.8M. Four stacking checks flag 231 lines, $458K at stake. Missed USMCA claims: $1.2M of base duty, $402K still claimable, and $926K of 2026 stack duty a claim would have avoided.

Corrections: 4,596 candidate lines. $1.78M overpaid and still recoverable and $1.85M underpaid, on 1,662 lines; 514 more lines need a correction that changes no duty and 1,193 are fixed at source; 153 lines are due within 30 days; $1.70M of overpayments is closed. Section 122: $9.9M in dispute on 1,214 entries, none liquidated; 119 entries ($863K) liquidate within 30 days; $202K on 100 entries is a filing error. This is a calendar of dates, not a refund estimate.

The headline sentence on the summary report: "$79.2M of IEEPA duty is recoverable across three importers; $16.9M has a filing deadline within 90 days."

**What the 2026-12-18 class order moved.** The order moved 1,536 entries ($29.2M of IEEPA duty) off the File protest and File at CIT routes: those importers no longer need to sue, and wait for CBP to open CAPE Phase 3 to class members. Before the order, on the same data and date: File protest 473 entries, File at CIT 1,063 entries. Total IEEPA duty is the same either way.

These numbers have changed several times. On 2026-12-20 and 2026-12-21 the correction router, the drawback ledger and the Section 122 refund deadlines were added (walkthroughs 09 to 11), and the drawback figure was rebuilt as a claimable total. Earlier on 2026-12-20 the data was extended to December with the 2026 duty stack (new entries, lines and duty; the original entries and the IEEPA total did not move), the analysis date moved from 2026-11-22, and the class-member rule was added, which re-sorted the routes. Before that, fixing the HTS parser (`01_refdata.md`) changed base rates for some codes, the regenerated data shifted every total, and the 90-day metric now excludes passed deadlines. That is the point of rendering docs from `outputs/metrics.json`: the README followed automatically; only these hand-written study notes had to be updated.

## Reading order

1. `01_refdata.md`: where the real-world reference data comes from and the cache fallback.
2. `02_synth.md`: how the fake importers, entries and defects are made.
3. `03_warehouse_sql.md`: the DuckDB layers and how IEEPA duty is identified.
4. `04_validation.md`: the first ten checks and how they are scored (the four duty stack checks are in `08_tariff_stack.md`).
5. `05_analytics.md`: the refund rule engine with worked examples, drawback, FTA, scenarios.
6. `06_deliverables_and_handoff.md`: plain labels, the home page, the topic pages and the full report, the two-page app, templates, Power BI, Alteryx, Power Automate.
7. `08_tariff_stack.md`, `09_corrections.md`, `10_drawback_workbench.md`, `11_section_122_calendar.md`: the 2026 duty stack and the three modules built on it.
8. Then `review_questions.md` and `sql_katas.md` in this folder, and the customs primers in `docs/domain/`.

Read each walkthrough with the code open beside it. Line references look like `src/analytics/refund_triage.py:69`.

## Glossary (25 terms)

Customs facts below are summarized from `docs/domain/` and `config/refund_rules.yaml`, which carry the citations.

1. **ACE** (Automated Commercial Environment): CBP's trade processing system. Entries, liquidations, protests and CAPE declarations all live in ACE. The synthetic tables are modeled on ACE entry summary data.
2. **CBP Form 7501**: the entry summary. Header blocks (entry number, type, port, entry date) map to `entry_header`; each line carries one or more HTS numbers, which is why `entry_tariff` exists as its own table.
3. **Entry type 01 / 11**: 01 is a formal consumption entry (free and dutiable); 11 is an informal entry, for shipments up to $2,500. 365 of the 11,994 synthetic entries (3%) are type 11 and pay no MPF.
4. **Liquidation**: CBP's final computation of duty on an entry. In practice ACE auto-liquidates on a 314-day cycle, posted on Fridays; by statute an entry is deemed liquidated one year after entry.
5. **Extension**: CBP can extend liquidation in one-year steps, three years of extensions in all, so up to four years from entry. Modeled as `extension_flag`, 5% of entries.
6. **Protest**: the importer's challenge to a liquidation, due within 180 days after liquidation (19 U.S.C. 1514). The CIT has held IEEPA collection is not protestable, so an IEEPA protest is protective at best.
7. **PSC** (Post Summary Correction): an amendment to an entry summary before liquidation (within 300 days of entry and at least 15 days before scheduled liquidation). CBP says PSCs may not be used for IEEPA refunds, but a PSC is the fix for an IEEPA heading filed outside the window on an unliquidated entry.
8. **CAPE** (Consolidated Administration and Processing of Entries): CBP's IEEPA refund process in ACE. Phase 1 opened 2026-04-20 for unliquidated entries and entries liquidated within 80 days; Phase 3 opened 2026-10-06 for CIT plaintiffs with older entries.
9. **CIT**: the U.S. Court of International Trade, the court for customs and tariff disputes.
10. **28 U.S.C. 1581(i)**: the CIT's residual jurisdiction, used for IEEPA refund suits. 28 U.S.C. 2636(i) gives two years from accrual; this project treats accrual as the deposit date, proxied by entry date (D009).
11. **Chapter 99**: the HTSUS chapter for temporary and additional duties. An entry line reports the 9903 number(s) first, then the base 10-digit HTS.
12. **IEEPA**: the International Emergency Economic Powers Act. The Supreme Court held on 2026-02-20 (*Learning Resources v. Trump*) that it does not authorize tariffs. Collection covered goods entered 2025-02-04 to 2026-02-23 inclusive.
13. **Reciprocal duties**: IEEPA duties under 9903.01.25 (10% baseline) and country-specific 9903.01 and 9903.02 headings, including the 15% all-in "top-up" structure for the EU, Japan and Korea.
14. **Fentanyl duties**: IEEPA duties on Mexico (9903.01.01), Canada (9903.01.10) and China (9903.01.20, then 9903.01.24) in the generator schedule. USMCA-qualifying goods from Canada and Mexico became exempt from 2025-03-07.
15. **Section 301**: duties under the Trade Act of 1974. The China duties (9903.88 headings) are not affected by the ruling, so never refundable here, and must be kept apart from IEEPA. Two more Section 301 actions started in July 2026, on Brazil and on forced labor (9903.05 headings); see `08_tariff_stack.md`.
16. **SPI "S"**: Special Program Indicator for a USMCA preference claim, reported on the line (`spi_code`). Without it, the importer pays the general (MFN) rate.
17. **USMCA**: the US, Mexico, Canada agreement. A missed claim can be made post-importation within one year (19 CFR 182.31).
18. **MID** (Manufacturer Identification Code): identifies the foreign manufacturer on each line, built from country, name letters, street number and city. Missing MIDs are defect V02.
19. **Drawback (j)**: unused merchandise drawback, 19 U.S.C. 1313(j). By direct identification (j)(1), the imported goods themselves are exported within five years and 99% of their duty comes back. By substitution (j)(2), goods of the same 8-digit HTS stand in, at 99% of the lesser of the duty paid on the import and the duty the exported article would pay.
20. **MPF** (Merchandise Processing Fee): 0.3464% ad valorem on formal entries, with a minimum of $33.58 and maximum of $651.50 (FY2026 values, applied to all years as a simplification).
21. **GRI** (General Rules of Interpretation): the six rules that govern HTS classification, applied in order (GRI 1 heading text first). Practiced in `exercises/classification/`.
22. **HTS10 / HTS8**: the 10-digit statistical line and the 8-digit tariff line. Duty rates are set at 8 digits; digits 9 and 10 are statistical suffixes. Drawback substitution matches on 8 digits.
23. **CROSS ruling**: a CBP binding ruling found in the Customs Rulings Online Search System (rulings.cbp.gov). Each classification exercise cites one.
24. **Star schema**: fact tables (entry line, tariff line, refund, correction, drawback) at the center, each joined many-to-one to dimension tables (importer, broker, date, HTS, country, recovery path). Built for Power BI in `exports/powerbi/`.
25. **Precision / recall**: for a validation check, precision = true positives / flagged; recall = true positives / injected. Scored against the generator's `defect_log`.

## Try it yourself

1. Run `make warehouse validate` (after a full `make all`) and confirm the scorecard in `outputs/dq_scorecard.csv` is unchanged. Then explain why `validate` cannot run before `warehouse` but `transpile` could run any time.
2. Open `.venv/bin/python` and run `import duckdb; c = duckdb.connect('data/warehouse.duckdb', read_only=True); c.sql("SELECT schema_name, table_name, estimated_size FROM duckdb_tables() ORDER BY 1, 2").show()`. Match every table to a row of the flow diagram above.
3. Change `as_of_date` in `config/refund_rules.yaml` to `2026-12-22` and run `make synth warehouse validate analytics deliverables`. All four data steps are needed (DECISIONS.md D022): the generator decides liquidation status and protests against `as_of_date` (`src/synth/generate.py:348`, `379`) and the warehouse computes `days_since_liquidation` from it (`ref.params`). On real client data only the triage would rerun, because liquidation status would come from ACE. Note which README rows move (CAPE now should shrink as entries pass day 80). Revert and rebuild afterward.
