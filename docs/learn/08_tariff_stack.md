# Walkthrough 8: the 2026 duty stack

All entry data is synthetic. Figures are from the run with analysis date 2026-12-20. The rules, with sources and 32 worked examples, are in [../domain/10_tariff_stack_2026.md](../domain/10_tariff_stack_2026.md).

## What this module does

- Answers one question for any line: which Chapter 99 rows does this product, from this origin, entered on this date, carry, and at what rate?
- Keeps the answer in data, not code: `config/tariff_stack.yaml` (programs) and `data/reference/stack_scope.csv` (products).
- Uses the same answer three times: the generator files it, four checks compare filings with it, and the scenario model re-prices lines with it.

Result on this data: From 2026-02-24 the same importers paid $46.6M under the duties that apply after IEEPA: the Section 122 surcharge ($10.1M), the two 2026 Section 301 actions ($10.5M and $1.1M) and Section 232 on auto parts and metals ($12.2M and $12.8M). Four stacking checks found 231 lines carrying $458K of duty that was not owed or not filed.

## Files, in the order to read them

| File | What it is |
|---|---|
| `config/tariff_stack.yaml` | The rules. One block per program: window, duty, country tiers, caps, exemptions, drawback flag, source, confidence |
| `data/raw/tariff_stack/` | The cached CBP messages, product lists and Federal Register texts the rules were read from |
| `src/refdata/stack_scope.py` | Builds `stack_scope.csv` by matching every HTS code against CBP's product lists |
| `src/refdata/stack_headings.py` | Builds `stack_ch99.csv`: every heading the rules use, and the cached document it was found in |
| `src/common/tariff_stack.py` | The engine: `Stack.layers_for(...)` |
| `tests/test_tariff_stack.py` | The 32 worked examples and the property tests |
| `src/synth/generate.py` | Files the engine's rows on each synthetic line; plants four kinds of wrong filing |
| `sql/duckdb/30_validation/10_` to `13_` | Checks V11 to V14 |
| `src/analytics/scenario.py` | Baseline and what-ifs priced with the engine |

## The three shapes of rule

1. **Flat duty.** A heading and a rate for a country or for everyone. Section 122 is 9903.03.01 at 10% for all origins. The forced-labor Section 301 duty has a 10% tier and a 12.5% tier, one heading per economy.
2. **Cap that includes the column 1 rate.** For the EU and Taiwan (10%) and Japan, Korea and Switzerland (12.5%), the Section 301 duty tops the column 1 rate up to the cap. Two headings per economy: one for "below the cap" that carries the difference, one for "at or above" that carries zero. `Stack._cap` is eight lines and also prices Section 232 auto parts from Japan, the EU and Korea, which have the same shape at 15%.
3. **Exemption.** Tested in the order written in the file; the first that matches replaces the duty with a zero-duty filing heading. Three tests exist: the product is on the program's annex list, the line carries a Section 232 heading, or the goods entered free of duty under USMCA.

Section 232 is different in kind: it is decided by product, not country, and it switches Section 122 and both 2026 Section 301 duties off. That is why `layers_for` computes Section 232 first and passes `s232_goods` to the country programs.

## `Stack.layers_for`, line by line

- Inputs: `hts10`, `origin`, `entry_date`, `base_rate_pct` (the column 1 general rate, which the caps are measured against), `usmca_claimed`, `usmca_duty_free`.
- `section_232(...)`: looks the code up in the scope table. Auto parts: USMCA-eligible parts of Canada or Mexico file 9903.94.06 at 0%; Japan, EU and Korea go through the cap; everyone else pays 9903.94.05 at 25%. Metals: 9903.82.02 at 50% or 9903.82.09 at 25%, from the later of 2026-04-06 and the date the code joined the list.
- `_china_301(...)`: the round 1 mapping by chapter, moved into the rules file unchanged.
- `_country_program(...)` for Brazil, forced labor and Section 122: is the window open, does the origin fall in a tier or cap, does an exemption apply.
- IEEPA: delegated to the round 1 schedule, untouched.
- The result is sorted by `reporting_order`, the order CBP gives for a line.

**Why exemptions are rows.** On an ACE entry summary the filer reports the exemption heading (9903.05.90 for Section 232 goods, 9903.05.38 for an EU good already at 10%). Filing them in the data means a check can tell "exempt and said so" from "nothing filed", which is what V14 relies on.

## How the product scope is built (`stack_scope.py`)

CBP attaches product lists to its messages: the auto parts list, the metals list, the forced-labor list, the Brazil list, the Section 122 annex. The script reads the text of each, pulls out every HTS number with a regular expression, and marks a 10-digit code as covered when it starts with a listed entry (the lists name provisions at 4 to 10 digits). The matched entry is kept in a `matched_*` column, so each flag traces to a line of a CBP document. No code is typed.

Two judgment calls, both written in the rules file: a listed provision counts as an auto part only under the auto importer's headings (laptops under 8471 are on the list but are not vehicle parts), and auto parts win over metals when a code is on both lists.

## How the generator stays honest (`generate.py`)

- **Segments.** The original date range runs on the original random stream. July to December 2026 runs on a second stream (`seed + 1`). `tests/test_synth.py::test_later_segment_does_not_move_round_one` compares the original entries with a fingerprint recorded before the change; IEEPA duty filed is still $79.2M.
- **Rows from the engine.** For each line the generator asks `layers_for` and files what comes back. `test_filed_chapter_99_rows_equal_the_engine` re-computes every clean line and requires equality.
- **Four wrong filings**, drawn from a third stream so they cannot shift any other draw: the forced-labor duty missing, a capped economy charged the full rate, Section 232 goods also charged the forced-labor duty, and Section 122 filed up to 45 days outside its window.

## The four checks

| Check | Rule | Flagged | Planted | Precision | Recall | Duty at stake |
|---|---|---:|---:|---:|---:|---:|
| Section 232 goods also charged Section 301 | `s232_duty > 0` and `s301fl_duty > 0` on one line | 60 | 60 | 1.000 | 1.000 | $127,398 |
| Section 122 duty outside its dates | a 9903.03.01 duty row with an entry date outside the window in `ref.params` | 107 | 107 | 1.000 | 1.000 | $201,818 |
| Section 301 cap not applied | column 1 rate plus the Section 301 rate filed exceeds the country's cap | 22 | 22 | 1.000 | 1.000 | $29,760 |
| Section 301 duty line missing | covered economy, on or after the start date, no heading of the program on the line | 42 | 40 | 0.952 | 1.000 | $98,563 |

These are exact comparisons with a rule, so they score at or near 1.0. The few false positives are duplicate lines that copy a planted defect (the copy has a different line number), the same effect as in the round 1 checks. I did not plant artificial near-misses here: for a date window or a cap there is no honest borderline case to invent.

## Scenario baseline (`scenario.py`)

The baseline used to be "base duty plus China Section 301". It is now today's stack: each line of the 12 months ending on the analysis date is re-priced with `layers_for` on the analysis date, so a March line that paid the Section 122 surcharge is priced as it would be today. Presets are keyed in `config/analytics.yaml`. Two change the rules themselves (`changed_stack`): raise the forced-labor 10% tier to 12.5%, and widen Section 232 to a new product group, which adds a 25% duty and removes the forced-labor duty on those goods because of the exemption.

## What is simplified, and what to say about it

- Section 232 starts on 2026-02-24 for auto parts and 2026-04-06 for metals. Before April the metals duty was charged on metal content, which this data does not carry.
- The 15% metal-weight test is assumed met. Use-based exemptions, in-transit goods and Chapter 98 are not modeled.
- Capped duties are filed as base duty plus the difference; CBP's default for auto parts is the full amount on the Chapter 99 row.
- Headings were verified in CBP and Federal Register documents, not the live HTS, because the USITC API refused requests on 2026-12-20.
- Stacking the forced-labor duty on the China and Brazil Section 301 duties is medium confidence: the notice says goods stay subject to "other duties" and exempts neither.

## Questions to expect

- "A Japanese auto part with a 2.5% base rate: what does it pay?" 15% all in, so 12.5% under 9903.94.43; no forced-labor duty because Section 232 goods are exempt (9903.05.90).
- "Why did the Section 122 surcharge not apply to steel bolts?" The proclamation says it does not apply in addition to Section 232; the line files 9903.03.06.
- "What does a missed USMCA claim cost now?" The base duty, plus 10% forced-labor duty, or 25% if the good is an auto part. On this data the missed-claim lines paid $926K of such duty.
- "How do you know the new months did not disturb the old data?" A recorded fingerprint of every original entry, line, tariff row, invoice and export, compared on every test run.
- "What would you change with real data?" Replace the scope table with the client's classifications, add the content-value split for pre-April metals, and model the exemptions that depend on use.
