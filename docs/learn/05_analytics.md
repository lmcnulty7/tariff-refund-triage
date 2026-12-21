# 05 Analytics: `src/analytics`, `config/refund_rules.yaml`, `config/analytics.yaml`, `sql/duckdb/40_analytics`

> **Dated figures.** This walkthrough was written on the 2026-11-22 run (git tag `v1-2026-11-22`). On 2026-12-20 the analysis date moved, a class-member route was added for the court order of 2026-12-18 and the drawback screen began excluding Canada and Mexico exports (DECISIONS.md D079 to D081). Figures marked 2026-11-22 below are from the earlier run; current figures are in the README and `outputs/metrics.json`.

## What this module does

- **Refund triage**: routes each of the 3,808 entries that paid IEEPA duty ($79.2M) to a recovery path from `config/refund_rules.yaml`, computes its deadline and deadline bucket, maps it to one of four reader-facing routes, and ranks an action list (deadline bucket first, then IEEPA duty).
- **Drawback, FTA, scenarios**: substitution drawback on non-IEEPA duty ($4.59M), missed USMCA claims ($1.01M base duty overpaid, $221K still recoverable), and landed-cost what-ifs on the last 12 months.
- All entry-level data is synthetic; rules, windows and rates are sourced. Everything is written to `marts.*`, `outputs/*.csv` and `outputs/analytics_metrics.json` by `src/analytics/run.py`.

## `config/refund_rules.yaml`

Four blocks: `as_of_date: "2026-11-22"` (fixed for reproducibility, D022); `ieepa_collection_window` 2025-02-04 to 2026-02-23 (CSMS 67834313); `timelines` (314-day liquidation, 180-day protest, 2-year 1581(i) with accrual at deposit proxied by entry date, refund interest); and `recovery_paths`, evaluated top to bottom, first match wins:

| order | id | conditions | deadline |
|---|---|---|---|
| 1 | CAPE_PHASE_1 | status in UNLIQUIDATED, EXTENDED, SUSPENDED | none yet |
| 2 | CAPE_PHASE_1_RECENT_LIQ | LIQUIDATED, days <= 80, no protest | liquidation + 80 |
| 3 | CAPE_AFTER_PROTEST_WITHDRAWAL | LIQUIDATED, days <= 80, protest filed | liquidation + 80 |
| 4 | CAPE_PHASE_3_CIT_PLAINTIFF | LIQUIDATED, days >= 81, importer has a CIT action | none |
| 5 | PROTEST | LIQUIDATED, 81 to 180 days, no protest, no CIT action | liquidation + 180 |
| 6 | CIT_LITIGATION | LIQUIDATED, days >= 81, no CIT action | entry date + 730 |
| 7 | NOT_ELIGIBLE | none (catch-all) | none |

Each rule carries `action`, `source_url`, `confidence` and a `note`. Order does work: rule 6 has no protest condition at all, because rule 5 already took the 81 to 180 day, no-protest entries; what remains is over 180 days, or 81 to 180 with a protest on file.

## `src/analytics/refund_triage.py`

**Key lines.**

- `ALLOWED_CONDITIONS` and `load_rules` (`refund_triage.py:22-38`): a rule using any other condition key raises `ValueError` on load. A typo in YAML fails loudly instead of silently matching everything.
- `matches` (`refund_triage.py:41-51`): each condition present must hold. A day-count condition with `days is None` fails, so an unliquidated entry can never match a day rule.
- `deadline_for` (`refund_triage.py:54-62`): `basis` is `liquidation_date`, `entry_date`, `as_of_date` or `fixed`, plus `days`.
- `OUTSIDE_WINDOW_RULE` and `assign_path` (`refund_triage.py:65-86`): before the YAML rules, an entry dated outside the collection window goes to REVIEW_OUTSIDE_WINDOW (D024). Its IEEPA heading was a filing error, fixed by PSC if unliquidated or protest within 180 days of liquidation, so the deadline is `liquidation_date + 180`.
- `triage` (`refund_triage.py:108-140`): `entries[entries.ieepa_duty > 0]` (line 111) skips entries whose only IEEPA rows are 0% exemption headings, since there is nothing to refund. `_clean` turns pandas `NaT`/`NaN` into `None` and Timestamps into dates.
  It also casts `days_remaining` and `days_since_liquidation` to pandas nullable `Int64` (line 129), so the CSVs say `15`, not `15.0`, and blanks stay blank. Lines 137-139 add the reader-facing columns `importer_name`, `route` and `issue` next to the codes, using `src/common/labels.py`.
- `deadline_bucket` (`refund_triage.py:89-99`): 1 due within 7 days, 2 due in 8 to 30, 3 due in 31 to 90, 4 over 90, 5 no deadline yet, 6 deadline passed. The "1:" to "6:" prefixes make string order equal priority order.
- `action_list` (`refund_triage.py:143-157`): sort by `deadline_bucket`, then `ieepa_duty` descending, then `days_remaining` and `entry_number` as tie-breakers so the order is deterministic (D041, replacing D025). `sql/duckdb/40_analytics/03_refund_action_rank.sql` computes the same order with `ROW_NUMBER() OVER (ORDER BY bucket_order, ieepa_duty DESC, ...)`, and `tests/test_analytics.py::test_sql_ranking_matches_python` checks the two agree entry for entry.

**Why deadline before amount.** A ranking by dollars alone would put a $900K entry due in 15 days above a $1K entry due tomorrow. Tomorrow's entry then misses its CAPE cutoff and moves to a protest or a CIT case: slower, costlier, and less certain. The $900K entry still has two weeks. Buckets also map to work queues ("this week", "this month"), which is how a filing team actually plans. The cost: inside a bucket, an entry due in 7 days can rank below one due in 1 day if it is larger, which is acceptable because both fit in the same week.

### Worked example 1: `NB7-0106284-5` (Northbridge, IMP-A, rank 101 on the action list)

Eleven lines of Chinese auto parts, entered 2025-11-06, entered value $439,280. Every line carries fentanyl 9903.01.24 at 20% ($87,856.00) and reciprocal 9903.01.25 at 10% ($43,928.00), so IEEPA duty is **$131,784.00** (30% of value; the China fentanyl rate fell to 10% only from 2025-11-10). Section 301 ($109,820.00) and base duty ($8,679.66) are not refundable. Liquidated Friday 2026-09-18; `days_since_liquidation = 65`; no protest; IMP-A has no CIT action.

- Inside the window (2025-02-04 <= 2025-11-06 <= 2026-02-23), so the YAML rules apply.
- Rule 1 fails: status is LIQUIDATED.
- Rule 2: LIQUIDATED, 65 <= 80, `protest_filed` false. **Match: CAPE_PHASE_1_RECENT_LIQ.**
- Deadline 2026-09-18 + 80 = **2026-12-07**; 15 days remaining; bucket "2: due in 8 to 30 days"; route "Claim in CAPE".
- It is the largest refund in bucket 2, so it is the first entry of that bucket: rank 101, behind all 100 entries due within 7 days. Under the first version of the ranking (buckets of 30, 90 and 180 days) it was rank 1, ahead of entries due tomorrow. That is the case the redesign fixed: rank 1 is now `HL2-0105610-3` (Harborline, $97K, due 2026-11-23, 1 day left).

Side note: the 9903.01.25 rows carry `ieepa_program = RECIPROCAL_BASELINE` even though this is China, because staging labels each heading with `MIN(program)` (see `03_warehouse_sql.md`). Dollars are right; the label is coarse.

### Worked example 2: `NB7-0111709-4` (IMP-A)

Seven Indian lines entered 2025-09-18, value $152,415. Each carries 9903.02.26 (India reciprocal, 25%) and 9903.01.84 (Russian-oil order, 25%), $38,103.75 each: IEEPA **$76,207.50**. Liquidated Friday 2026-08-07, 107 days ago, no protest, no CIT action.

- Rules 1 to 3 fail (liquidated, 107 > 80). Rule 4 fails (`cit_action_filed` false).
- Rule 5: 81 <= 107 <= 180, no protest, no CIT action. **Match: PROTEST.**
- Deadline 2026-08-07 + 180 = **2027-02-03**; 73 days; "3: due in 31 to 90 days"; route "File protest". The action text also says to file a 1581(i) action in parallel, because CAPE will not take these entries and the CIT treats IEEPA collection as non-protestable.

### Worked example 3: `NB7-0104869-5` (IMP-A)

Five Chinese lines entered 2025-05-08, value $120,942, during the 125% reciprocal period: 9903.01.63 at 125% ($151,177.50) plus fentanyl 9903.01.24 at 20% ($24,188.40) = **$175,365.90** of IEEPA duty, more than the goods' value (Section 301 of $30,235.50 is on top and stays paid). Liquidated 2026-03-13, 254 days ago; protest filed 2026-06-02; no CIT action.

- Rules 1 to 4 fail. Rule 5 fails twice over (254 > 180, and a protest is on file).
- Rule 6: liquidated, 254 >= 81, no CIT action. **Match: CIT_LITIGATION.**
- Deadline entry date + 730 = **2027-05-08** (accrual at deposit, the conservative choice, D009); 167 days; "4: due in over 90 days"; route "File at CIT".

### Deadline buckets

| bucket | entries | IEEPA duty |
|---|---:|---:|
| 1: due within 7 days | 100 | $1.66M |
| 2: due in 8 to 30 days | 383 | $7.66M |
| 3: due in 31 to 90 days | 792 | $16.83M |
| 4: due in over 90 days | 856 | $16.54M |
| 5: no deadline yet | 1,625 | $36.40M |
| 6: deadline passed | 52 | $0.12M |

Bucket 5 is CAPE_PHASE_1 (a deadline starts only once the entry liquidates), CAPE Phase 3 (no published cutoff) and unliquidated outside-window entries. Bucket 6 holds only REVIEW_OUTSIDE_WINDOW entries whose protest window has closed; it ranks last because no filing can still meet that deadline. Bucket 1 is almost all CAPE entries at day 79 after liquidation (deadline tomorrow, 2026-11-23): liquidation happens on Fridays, so each week a batch crosses the 80-day line together.

**What changed and why: the 90-day headline.** `build_metrics` (`run.py:82`) now computes `t[t.days_remaining.between(0, 90)]`: buckets 1 to 3, $26.2M on 1,275 entries. The first version used `days_remaining <= 90`, which also counted passed deadlines (negative values) and disagreed with the app and the Power BI measure, both of which use 0 to 90. "Due within 90 days" should mean still actionable; passed deadlines are reported as their own bucket.

Note that `cape_any_phase_duty` in `build_metrics` uses `path_id.str.startswith("CAPE")`, so it includes Phase 3 ($52.4M); the name says so (it was once called `cape_ready_duty`, which hid that). It equals the reader-facing "Claim in CAPE" route total. Inside it, the CAPE-now detail ($30.3M on 1,405 entries) excludes Phase 3 (`CAPE_NOW_PATHS` in `src/deliver/metrics.py`); know which one you are quoting.

`build_metrics` also writes the new summary figures: `dq_flagged_duty` ($15.9M on 876 entries with at least one data-quality flag, the "held up by filing errors" KPI), `no_deadline_duty`, `deadline_passed_duty`, and totals by route and by bucket.

## The class-member rule and "what moved" (added 2026-12-20, D081)

**What happened.** On Friday 2026-12-18 the Court of International Trade ordered class relief (Freestyle World, Slip Op. 26-156): CBP must reliquidate class members' entries liquidated more than 80 days ago once a CAPE declaration is accepted. Before that, an importer without its own court case had two routes for those entries: a protest inside 180 days and a 1581(i) action inside two years.

**What changed in the project.** One rule in `config/refund_rules.yaml`, `CLASS_MEMBER_CAPE_PHASE_3`, placed ahead of `PROTEST` and `CIT_LITIGATION`: liquidated, more than 80 days, no CIT action of its own. It has no deadline because CBP has not opened the filing (the order gives it 60 days to program CAPE and 30 more to give notice). No engine code changed for the routing itself.

**Three small additions around it.**
- `load_rules(disable=...)` and an `enabled` flag per rule (`refund_triage.py`). Switching the class rule off gives the routing as it stood before the order.
- `what_moved(before, after)` joins the two triage results on entry number and groups by route before and after. `run.py` writes `outputs/refund_what_moved.csv`. The test `test_class_order_moved_routes_not_dollars` requires the same entries and the same dollars in both.
- Each class-route entry keeps `fallback_route` and `fallback_deadline_date` from the "before" run, because the government reserved its appeal rights.

**Result on this data (2026-12-20).** The order moved 1,536 entries ($29.2M of IEEPA duty) off the File protest and File at CIT routes: those importers no longer need to sue, and wait for CBP to open CAPE Phase 3 to class members. $11.4M on 617 of those entries would have a fallback deadline within 90 days if the order were stayed.

**Why a fifth reader route.** "Claim in CAPE" means a filing is open today. The class entries have a claim but nothing to file yet, so they read "Wait for CAPE class phase" (`common/labels.py`). Putting them under "Claim in CAPE" would overstate what can be done this week.

**Questions to expect.** "Why keep the old rules in the file?" They are the fallback if the order is stayed or reversed, and they are what the comparison runs. "Is the class route certain?" No: confidence is medium in the rules file because the order is not implemented yet and can be appealed. "How do you know nothing else changed?" The total IEEPA duty is identical under both rule sets, to the cent.

## `src/analytics/drawback.py`

> **Superseded on 2026-12-20.** The screen described here became a claim ledger with two methods, the lesser-of limit and direct identification for Canada and Mexico. Read [10_drawback_workbench.md](10_drawback_workbench.md) for the current module; the text below describes the first version.

**USMCA destinations are left out (D080).** 19 U.S.C. 1313(j)(4)(A) says exporting substituted merchandise to a USMCA country is not an exportation for substitution drawback. `screen` drops exports whose destination is in `usmca_countries` (config) before matching, then runs the same matching once more with every export, so the summary shows both the estimate and what it would have been (`estimate_if_all_exports_counted`). The first version of this project sent every synthetic export to Canada or Mexico and reported the larger figure; a review caught it. If asked about drawback, lead with this rule.

**Designation logic** (`drawback.py:23-75`). Import pool: formal (type 01) lines with quantity, `eligible_duty = base_duty + s301_duty` (line 33, IEEPA excluded, D026), `duty_per_unit`, and imports still inside the 5-year claim window from `as_of` (line 40). Sorted by `duty_per_unit` descending (line 41), grouped by `(importer_id, match_key)`. Exports are processed in date order; for each, walk the group and draw quantity from import lines entered on or before the export date (line 51) and within 5 years before it (line 53), decrementing `remaining` so no import unit is designated twice. Highest duty per unit first is what claimants do: it maximizes the refund. Refund = 99% x designated duty (line 62).

**The "Other" 10-digit rule** (`match_key`, `drawback.py:18-20`; `run.py:49-50`). Substitution normally matches on 8-digit HTS, but 19 U.S.C. 1313(j)(5) requires 10 digits when the 8-digit description begins with "Other", since "Other" baskets group unlike goods. `run.py` builds the set from `ref.hts` (239 such 8-digit codes); 1,090 of the 4,050 matches are keyed at 10 digits. The set depends on `description_8digit` being right, which is one reason the HTS parser fix mattered: before it, a combined 8 and 10-digit row inherited its neighbor's description, and this set had 343 codes.

**Results.** IMP-A $3.07M from 1,854 exports, IMP-B $1.52M from 807; IEEPA excluded from the base $2.29M. Every export matched, because the generator builds each export from one of the importer's own import lines. On real data, unmatched exports would be a finding.

**Not modeled.** The "lesser of" limit in 19 CFR 190.32 (exports share the import's HTS here, D026) and claim preparation costs.

## `src/analytics/fta.py`

Joins lines to the part master, keeps CA/MX lines whose origin matches the part master and which are `usmca_eligible` (`fta.py:19-20`), and marks `claimed = spi_code == "S"`. Missed lines get `claim_deadline = entry_date + 1 year` and `base_duty_recoverable` only if the window is still open (`fta.py:23-26`). Utilization is 88.0%, 87.5% and 87.5% (the generator's 12% miss rate), with 1,177 missed lines (equal to V08's count).

**Double-count avoidance (D027).** Missed USMCA claims also paid fentanyl IEEPA duty ($2.37M across importers). That money is already in the refund triage, so FTA reports it as `ieepa_duty_on_missed` for context and adds only base duty to the FTA total. Same principle as drawback: each dollar is recovered through exactly one route.

## `src/analytics/scenario.py`

**Baseline (D028).** `base_frame` (`scenario.py:16-25`) takes entries in the `config/analytics.yaml` window (2025-07-01 to 2026-06-30) and sets `baseline_duty = base_duty + s301_duty` and `baseline_landed = entered_value + baseline_duty + mpf_alloc`, with MPF allocated to lines by value share. IEEPA is left out even for months it was paid, because the question is "what does the post-ruling regime cost, and what if X changes?"

**Scenarios** (`apply`, `scenario.py:28-54`). Either an added ad valorem rate filtered by country, chapter and optional USMCA exemption, or `ieepa_as_of`, which re-runs the generator's `Schedule.lines_for` as of a date. For top-up countries it needs each line's actual column 1 rate, recovered as `100 * base_duty / entered_value` rounded to 2 decimals (line 34); rates are computed once per unique (origin, SPI, base rate) key for speed.

| scenario | IMP-A | IMP-B | IMP-C |
|---|---:|---:|---:|
| IEEPA rates as of 2025-12-01 reinstated | +12.7% | +20.1% | +20.7% |
| 15% global surcharge, USMCA claims exempt | +9.0% | +12.9% | +12.0% |
| China +25 points | +5.7% | +9.7% | +4.9% |
| Chapter 87 +25% on all origins | +9.2% | 0.0% | 0.0% |

Poke: no behavior change (sourcing shifts, price pass-through), ad valorem only, and Section 232 is not in the baseline.

## `src/analytics/run.py` and `sql/duckdb/40_analytics`

`run.py` reads marts into pandas, builds `dq_review_flags` per entry from V03, V04, V05, V06, V07 and V09 (`run.py:33-38`; the checks that can change the amount or validity of an IEEPA claim), runs the four analyses, saves each with `_save` (a mart table plus CSV), keeps the top 500 of the action list, then runs `40_analytics`:

- `01_ieepa_by_program_month.sql`: IEEPA duty by importer, program and entry month (231 rows), feeds the trend chart.
- `02_refund_by_path_deadline.sql`: refunds by importer, path and deadline month (57 rows) with a running total, `SUM(ieepa_duty) OVER (PARTITION BY importer_id ORDER BY deadline_month, path_id ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW)`. `'none'` sorts after every `YYYY-MM`, so undated refunds land at the end of each running total.

Why Python for the rule engine (D023): rules as data plus a 10-line matcher are easy to unit test (`tests/test_refund_rules.py`); the result is written back to the warehouse for SQL rollups.

## Try it yourself

1. In `refund_rules.yaml`, change CAPE's 80 to 90 in both `max_days_since_liquidation` and `deadline.days` of rules 2 and 3, and `min_days_since_liquidation` of rules 4 to 6 to 91. Run `make analytics`. Predict which path grows (CAPE_PHASE_1_RECENT_LIQ) and which shrinks (PROTEST). Revert.
2. Change `run.py:82` back to `t.days_remaining <= 90` (with `notna()`), run `make analytics docs`, and watch the README headline absorb the 52 passed entries. Explain to an imaginary client why that number would mislead them. Revert.
3. In `refund_triage.py`, change `RANK_ORDER` to sort by `ieepa_duty` alone and run `make analytics`. Find where `HL2-0105610-3` (1 day left) lands and what now sits at rank 1. Then run `pytest tests/test_refund_rules.py tests/test_analytics.py` and read which tests fail and why. Revert.
4. Move CIT_LITIGATION above PROTEST in the YAML. Predict what happens to the 515 PROTEST entries and why rule order is part of the logic.
