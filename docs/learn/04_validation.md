# 04 Validation: `sql/duckdb/30_validation` and `src/validation`

> **Dated figures.** This walkthrough was written on the 2026-11-22 run (git tag `v1-2026-11-22`). Four checks were added for the 2026 duty stack (V11 to V14); see 08_tariff_stack.md. The scorecard below is from the 2026-11-22 run; the current one is in the README. Current figures are in the README and `outputs/metrics.json`.

## What this module does

- Runs ten data quality checks (nine SQL files plus a rapidfuzz near-duplicate check) that write 4,451 exception rows to one table, `marts.dq_exceptions`, and one CSV per check to `outputs/exceptions/`.
- Scores nine of them against the generator's ground-truth `defect_log`: precision = flagged and injected / flagged, recall = flagged and injected / injected. Mean precision 0.996, mean recall 0.950.
- All entry-level data is synthetic, and the checks and generator share one rule set, so the scores measure whether each check is implemented correctly, not how it would perform on unknown real defects.

## The exceptions table (`00_exceptions_table.sql`)

One schema for every check: `check_id, importer_id, entry_number, line_number, part_number, detail, duty_at_stake`. Each check file is an `INSERT INTO marts.dq_exceptions SELECT ...`. Why one table: a reviewer gets one queue, the app gets one source, and the refund triage can attach flags per entry with one `STRING_AGG` (`src/analytics/run.py:33-38`). `duty_at_stake` gives each exception a dollar figure, so the queue can be prioritized.

## The checks

| check | business reason | SQL logic | flagged | injected | precision | recall |
|---|---|---|---:|---:|---:|---:|
| V01 MULTI_HTS_PART | the same part should always get the same classification; inconsistency signals an error and audit risk | parts filed under more than one HTS in the period (`COUNT(DISTINCT hts10) > 1`), lines whose HTS differs from part master | 570 | 567 | 0.995 | 1.000 |
| V02 MISSING_MID | the MID is a required 7501 line element | `mid IS NULL` | 474 | 472 | 0.996 | 1.000 |
| V03 ORIGIN_MISMATCH | origin drives IEEPA rates, Section 301 and USMCA; a wrong origin means wrong duty | declared origin <> part master origin | 621 | 617 | 0.994 | 1.000 |
| V04 DUPLICATE_LINE | a re-keyed line overpays duty and inflates the refund claim | `ROW_NUMBER() OVER (PARTITION BY entry, invoice number and line, part, hts10, origin, quantity, value ORDER BY line_number) > 1` | 296 | 296 | 1.000 | 1.000 |
| V05 VALUE_MISMATCH | entered value must match the transaction value on the invoice | `ABS(entered - invoice) > 0.02 * invoice` | 504 | 601 | 0.990 | 0.830 |
| V06 CH99_MISSING | an IEEPA heading that should have been reported was not | lines matching a schedule window (origin, date, no USMCA exemption) with `ieepa_line_count = 0` | 179 | 179 | 1.000 | 1.000 |
| V07 CH99_OUT_OF_WINDOW | IEEPA duty paid outside its window was never owed | IEEPA tariff rows whose entry date is before the heading's first effective date or after its last inclusive end date | 324 | 322 | 0.994 | 1.000 |
| V08 USMCA_NO_SPI | an eligible good filed without SPI "S" overpays base duty (and fentanyl duty after 2025-03-07) | CA/MX origin, matches part master, `usmca_eligible`, `spi_code IS NULL` | 1,177 | 1,168 | 0.992 | 1.000 |
| V09 HEADER_LINE_RECON | header totals must equal the lines | `fct_entry.header_line_mismatch` | 293 | not scored | | |
| V10 NEAR_DUP_PART | one item keyed twice and classified differently | rapidfuzz plus model-code rule (below) | 13 | 18 | 1.000 | 0.722 |

### Notes per file

- **V01** (`01_hts_vs_part_master.sql:4-21`). The `part_hts` CTE counts distinct HTS per part; the main query joins line to part master and `part_hts`. The `n_hts > 1` condition targets inconsistency. A part filed consistently under the wrong code would not be flagged: that is a classification review, not a data check. `duty_at_stake` is the line's base duty.
- **V02** (`02_missing_mid.sql`). Flags every line with a blank MID, formal or informal, so the ERP supplier master can be fixed at the source (the header comment says exactly this).
- **V03** (`03_origin_mismatch.sql`). `duty_at_stake` is the line's total duty, since origin affects every program.
- **V04** (`04_duplicate_lines.sql:5-18`). The window keeps the first occurrence (`rn = 1`) and flags later copies: the standard dedupe pattern and a common SQL question. The partition includes `invoice_number` and `invoice_line` (lines 9-10); see "What changed and why" below.
- **V05** (`05_value_vs_invoice.sql`). Join on `invoice_number` and `invoice_line`. `duty_at_stake = (invoice - entered) * total_duty / NULLIF(entered, 0)`: the duty underpaid (positive) or overpaid (negative), assuming duty scales with value. `NULLIF` prevents division by zero. The 2% tolerance absorbs whole-dollar rounding of entered value.
- **V06** (`06_ch99_missing.sql:4-28`). The `expected` CTE joins each line to `ref.ieepa_synth_schedule` with three conditions: country match (or `ALL` with the origin not in `excluded_countries`, tested with `POSITION(... IN ...) = 0`), `entry_date BETWEEN effective_date AND end_date` (schedule dates are inclusive), and not exempt as a USMCA claim after `usmca_exempt_from`. Then keep lines with `ieepa_line_count = 0`. This check uses the generator's schedule, so its recall is circular by construction.
- **V07** (`07_ch99_out_of_window.sql:15-20`). Uses the researched reference table instead, collapsed to one window per heading: `MIN(effective_date)` and `MAX(end_date_inclusive)`. This is a heading-level envelope: for 9903.01.63 (three China periods) it spans 2025-04-09 to 2025-05-13. A heading with a gap between periods would not be caught inside the gap.
- **V08** (`08_usmca_no_spi.sql`). `duty_at_stake = base_duty + ieepa_duty`. The FTA analytics later separate the two so IEEPA is not double counted.
- **V09** (`09_header_line_recon.sql`). Informational, entry grain, no line number, so it is not in the scorecard. Every one of the 293 is an entry with a duplicate line (`tests/test_warehouse.py::test_header_mismatch_only_with_duplicates`).

### What changed and why: the V04 key

The first version partitioned by entry, part, HTS, origin, quantity and value. It scored precision 0.958: 13 false positives that were not injected copies but the same part drawn twice in one entry with the same rounded quantity and value, each on its own invoice line. Injected duplicates copy the original's `invoice_line`; genuine second shipments do not. Adding `invoice_number, invoice_line` to the partition separates the two. On today's data the old key would flag 315 lines against 296 injected; the new key flags exactly the 296. The business argument is stronger than the score: two cartons of the same part on two invoice lines are legitimate, while the same invoice line keyed twice is not.

## `src/validation/fuzzy_parts.py` (V10)

**What it does.** Finds pairs of parts within an importer whose descriptions are near-identical but whose expected HTS differs.

**Key lines.**

- `normalize` (`fuzzy_parts.py:24-27`): uppercase, replace `P/O` with `PULLOVER`, strip punctuation to spaces, expand abbreviations from `EXPAND` (`ASSY` to `ASSEMBLY`, `FRT` to `FRONT`, `CTN` to `COTTON` and so on).
- `MODEL = re.compile(r"\b[A-Z]{1,2}\d{2,4}\b")` and `model_code` returns the last match (`fuzzy_parts.py:21`, `30-32`).
- `process.cdist(norm, norm, scorer=fuzz.token_sort_ratio, score_cutoff=threshold)` (`fuzzy_parts.py:41`): an all-pairs score matrix computed in C, much faster than a Python double loop. `token_sort_ratio` sorts words before comparing, so word order does not matter.
- `if require_model_match and (codes[i] is None or codes[i] != codes[j]): continue` (`fuzzy_parts.py:48`).

**The fuzzy-only vs model-code trade-off (D021).** With `require_model_match=False`, fuzzy score >= 88 alone flags 50 pairs with different HTS at 0.36 precision: all 18 injected pairs plus 32 legitimate variants that share a long stem, such as two brake pad sets differing only in model code. Adding the model-code rule gives 13 pairs at 1.00 precision but 0.72 recall. The 5 misses are exactly the twins whose model code was re-keyed with a hyphen (`b-528`, `e-697`, `c-250`, `K-500`, `D-284`): `normalize` turns `B-528` into `B 528`, the regex finds no code, and the pair is skipped. So the trade is recall 1.00 at precision 0.36 against recall 0.72 at precision 1.00. A reviewer would rather check 13 certain pairs than 50 mostly wrong ones; a cheap improvement is to rejoin a single letter and the digits after a hyphen in `normalize`.

## `src/validation/run.py`

**What it does.** Runs the SQL checks, runs V10, inserts V10 rows, scores everything, writes outputs.

**Key lines.**

- `CHECK_TO_DEFECT` (`run.py:16-22`) maps nine checks to defect types. V09 is deliberately absent.
- `score` (`run.py:25-42`):
  - Line checks: `flagged = set(zip(e.entry_number, e.line_number))`, `injected` likewise from `defect_log` (`run.py:33-36`). Sets, so a line flagged twice counts once.
  - V10: `frozenset((a, b))` (`run.py:29-31`) makes the pair unordered, since the check may report (A, B) while the log stores (twin, original).
  - `tp = len(flagged & injected)`; precision and recall with a NaN guard for empty sets.
- `macro_precision` and `macro_recall` (`run.py:80`) are unweighted means over the nine checks, so V10 (18 cases) weighs as much as V08 (1,168). Say "mean", not "overall", when you quote them.

## Why precision and recall are what they are

**Recall below 1 is designed (D018).** V05 misses 102 of 601, and all 102 are the "subtle" cases (entered at 98% to 99% of invoice) that sit inside the 2% tolerance; all 499 others are found. V10 misses the 5 hyphen re-keyed pairs.

**Every remaining false positive is a copy of a defective line (D020).** When a line with, say, a missing MID is duplicated, the copy also lacks a MID but has a new line number, and the log records it only as DUPLICATE_LINE. That explains all of V01 (3), V02 (2), V03 (4), V05 (5), V07 (2) and V08 (9). V04 and V06 have none. A reviewer would want those copies flagged anyway.

## Questions to expect

- "How would you score without ground truth on real data?" Sample exceptions for manual review to estimate precision; estimate recall by seeding known errors (as here) or by comparing against CBP outcomes (rate advices, liquidation changes).
- "Why SQL for most checks?" They are set-based joins and filters, they transpile to T-SQL, and the logic is readable by a broker or auditor.
- "Why 88?" Chosen with the model-code rule in place, where the threshold matters less. A threshold sweep plotted as precision and recall would be the next step.
- "How did you find the V04 problem?" By listing the false positives and looking at them, not just the score. They all had distinct invoice lines.

## Try it yourself

1. Remove `invoice_number, invoice_line` from the V04 partition, run `make validate`, and confirm about 315 flagged and precision near 0.94. Then explain why V09 stays at 293 either way. Revert.
2. Change the V05 tolerance from `0.02` to `0.005`. Predict recall rises to 1.000 (the subtle cases are 1% to 2% off) and check whether precision drops. Whole-dollar rounding is at most $0.50: about 0.1% on a formal line (at least $500), but up to 0.5% on a small informal line, so a few rounding-only exceptions may appear.
3. In a shell, run `near_duplicates(parts, threshold=80)` and `near_duplicates(parts, require_model_match=False, threshold=95)` on `marts.dim_part` and score them against the 18 logged pairs. Write one sentence on which you would ship and why.
