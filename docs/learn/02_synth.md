# 02 Synthetic data: `src/synth`

> **Dated figures.** This walkthrough was written on the 2026-11-22 run (git tag `v1-2026-11-22`). The generator now also runs a second date segment (2026-07-01 to 2026-12-18) on its own random stream and files the 2026 duty stack rows; see 08_tariff_stack.md. Current figures are in the README and `outputs/metrics.json`.

## What this module does

- Generates all entry-level data, which is synthetic: three fictional importers, 510 parts, 10,139 entries, 50,009 lines, 86,064 tariff rows, 49,713 invoice lines and 2,661 exports, dated 2024-01 to 2026-06, shaped like ACE entry summary data plus client ERP tables.
- Real inputs drive it: 10-digit HTS codes and general rates from `hts_reference.csv`, IEEPA Chapter 99 headings from `config/ieepa_synth_schedule.csv` (a subset of the researched reference table).
- Nine defect types are injected while lines are built, and each is logged in `defect_log` (4,240 rows), the ground truth used only for scoring the validation suite.

## `config/synth.yaml`

All knobs in one file: `seed: 20260220` (the decision date, easy to remember), date range, `target_lines: 50000`, lines per entry (Poisson, mean 5, max 12), 3% informal entries, liquidation settings, protest shares, FY2026 MPF values, defect rates, the simplified Section 301 map (D013), ports, and the three importers with origins mix, USMCA-eligible share, export share and product templates (`stem`, `hts6`, price range, unit).

Point to make: changing the scenario (for example more CIT plaintiffs, or a higher missing-MID rate) is a config edit, not a code edit.

## `config/ieepa_synth_schedule.csv` and `src/synth/schedule.py`

**What it does.** 21 rows, one general heading per program, country and date range, for example `9903.01.24, FENTANYL, CN, 2025-03-04 to 2025-11-09, 20%`. `end_date` here is **inclusive** (the last day the rate applied), unlike `ieepa_ch99.csv` where it is exclusive. `Schedule.lines_for(origin, entry_date, usmca_claimed, base_rate_pct)` returns the Chapter 99 lines a filer would report on one line.

**Key lines.**

- `_applies` (`schedule.py:54-57`): a row applies if its country equals the origin, or it is `ALL` and the origin is not in `excluded_countries` (the 10% baseline excludes CA and MX).
- Window test `r["effective_date"] <= entry_date <= r["end_date"]` (`schedule.py:64`): both ends inclusive.
- USMCA exemption (`schedule.py:66`): fentanyl rows for CA and MX carry `usmca_exempt_from = 2025-03-07`; a line with SPI "S" on or after that date gets no fentanyl duty.
- One heading per family (`schedule.py:68-71`): `key = (r["country"] != "ALL", r["effective_date"])`. Tuples compare left to right, so a country-specific row beats the `ALL` baseline, and among equals the later effective date wins. Vietnam on 2025-08-10 gets 9903.02.69 at 20%, not the 10% baseline. Different families stack: an Indian line on 2025-11-10 gets RECIPROCAL 9903.02.26 (25%) plus INDIA_RUSSIA_OIL 9903.01.84 (25%).
- **Top-up rates** (`schedule.py:36-46`, `to_line`). For the EU, Japan (from 2025-09-16) and Korea (from 2025-11-14) the deal was 15% all-in: additional duty = 15 minus the column 1 rate, and goods already at 15% or more report a 0% heading instead:

  ```python
  if base_rate_pct >= r["rate_pct"]:
      return Ch99Line(r["heading_if_base_at_or_above"], 0.0, ...)
  return Ch99Line(r["heading"], round(r["rate_pct"] - base_rate_pct, 4), ...)
  ```

  A German brake rotor at 2.5% MFN gets 9903.02.20 at 12.5%; a good at 16% would get 9903.02.19 at 0%.

**Why.** D015: the 171-row reference table includes carve-outs (donations, energy, Annex II) that the generator does not model. A small schedule keeps the generator simple, and `tests/test_reference.py` fails if any schedule heading is missing from the reference table or the live HTS.

## `src/synth/names.py`

- `supplier_name` (`names.py:24-26`) builds names from invented syllables plus a noun and a country suffix ("Talvor Precision GmbH"), so no real company appears.
- `mid` (`names.py:34-43`) follows the CBP MID construction: country, first three letters of the first two name words, up to four street digits, first three letters of the city. Canadian MIDs start with a province code (`XO` for Ontario), never `CA` (`names.py:42`).
- `entry_number` (`names.py:57-61`): filer code, 7-digit sequence, check digit. Luhn is a stand-in for CBP's check digit algorithm.

## `src/synth/generate.py`

### Parts (`build_parts`, `generate.py:91-150`)

For each importer and product template: pick two real 10-digit leaves under the template's 6-digit subheading (`generate.py:103`), then create 8, 10 or 14 variants (`generate.py:97`) with an attribute and a model code, for example `BRAKE PAD SET CERAMIC K482`. Each variant draws an origin from the importer's mix, a supplier (up to four per importer and origin), a price, and `usmca_eligible` only for CA or MX origin at the importer's eligible share (`generate.py:124`). 492 base parts plus 18 near-duplicate twins = 510.

### Entries, lines, tariff rows (the main loop, `generate.py:218-363`)

Per entry: pick an origin, a business day (months weighted 1.25 in early 2025 for front-loading, 0.8 in April and May 2025, `generate.py:162-172`), informal or formal, line count, entry number, a port (truck ports for CA and MX, otherwise ocean), then sample parts weighted by `popularity`.

Per line:

1. Value: lognormal around $14,000 (sigma 0.9), clipped to $500 to $400,000; informal entries $200 to $2,300 split across lines (`generate.py:246-247`). `quantity = round(value / unit_price)`, `invoice_value = qty * unit_price`, `entered_value` rounded to whole dollars.
2. Defects that change the line (below).
3. Base rate: 0 if SPI "S" and the HTS line is USMCA-free, else the general rate (`generate.py:285`). Both come from `hts_reference.csv`, so when the HTS parser was fixed (`01_refdata.md`), base duty on the affected codes changed and the data was regenerated.
4. Section 301 for China origin by chapter (`generate.py:287-290`); toys (chapter 95) get none.
5. IEEPA lines from the schedule (`generate.py:291-292`).
6. Tariff rows in 7501 order: Chapter 99 numbers first, base HTS last, each with `duty_amount = entered_value * rate / 100` (`generate.py:309-314`).

Then header totals are struck (`generate.py:328-329`), duplicates appended, and liquidation, protest and MPF set.

### The nine defect types and how each is logged

`DefectLog.add` (`generate.py:46-53`) records type, table, importer, entry, line, part, field, injected value and expected value.

| defect | rate (synth.yaml) | how it is injected | `generate.py` lines |
|---|---|---|---|
| MULTI_HTS_PART | 6 parts per importer, 35% of their lines | line filed under `alt_code`: another leaf in the same heading, preferring a different subheading | `204-208`, `259-262`, `153-158` |
| NEAR_DUP_PART | 6 pairs per importer | twin part with reformatted description (abbreviations, commas, case, 25% hyphen re-keyed model code) and a different HTS; used on 40% of lines where the original is drawn | `133-147`, `240-243`, `75-87` |
| MISSING_MID | 1.0% of lines | `mid` set to None | `263-266` |
| ORIGIN_MISMATCH | 1.2% of lines | declared origin replaced by another of the importer's origins; duty then follows the wrong origin | `252-257` |
| DUPLICATE_LINE | 0.6% of lines | line and its tariff rows copied with a new line number after header totals are struck | `331-338` |
| VALUE_MISMATCH | 1.2% of lines | entered value x 0.98 to 0.99 (15%, "subtle"), 0.6 to 0.88 (60%), or 1.12 to 1.3 (25%) of invoice | `267-274` |
| CH99_MISSING | 1.2% of lines that should carry IEEPA | IEEPA lines dropped | `293-296` |
| CH99_OUT_OF_WINDOW | 6.7% of candidate lines (see note) | an IEEPA heading applied to a line entered within 45 days before or after one of its schedule windows | `297-305` |
| USMCA_NO_SPI | 12% of eligible CA/MX lines | SPI "S" not claimed, so MFN base duty and (after 2025-03-07) fentanyl duty are paid | `276-282` |

Note on CH99_OUT_OF_WINDOW: a candidate line is one where no IEEPA line is due, there is no USMCA claim, and the entry date is within 45 days before or after one of the origin's schedule windows (`generate.py:297-299`). The test is `rng.random() < dr["CH99_OUT_OF_WINDOW"]` (`generate.py:300`) with `0.067` in the config. **What changed and why:** the first version stored `0.008` with a comment saying "of lines" and divided by 0.12 in code, so the config value did not mean what it said. Now the config number is the probability actually applied, and the comment names the denominator. A rate in a config file should be readable without opening the code.

### Liquidation timeline (`generate.py:343-358`)

`sched_liq = snap_to_weekday(entry_date + 314 +/- 10 days (+365 if extended), Friday)`. `snap_to_weekday` (`generate.py:181-182`) moves forward to the next Friday (`(4 - weekday) % 7` days). `liquidated = sched_liq <= as_of`, where `as_of` is `as_of_date` from `refund_rules.yaml`. Because the generator reads the analysis date, a new `as_of_date` needs a rerun from `make synth` (D022). Status is LIQUIDATED if past, otherwise EXTENDED or UNLIQUIDATED. Result: 7,963 liquidated (205 of them after an extension), 291 extended and still open, 1,885 unliquidated. D016: CBP did not suspend liquidation of IEEPA entries, so most 2025 entries are liquidated by the analysis date, which is exactly why the 80-day CAPE cutoff matters.

Protests (`generate.py:371-381`): only on liquidated entries carrying IEEPA, at 35% for IMP-A, 5% for IMP-B, 0% for IMP-C, filed 20 to 170 days after liquidation and only if that date is not after `as_of`. Result: 299, 44 and 0.

MPF (`generate.py:361-362`): 0.3464% of entry value clamped to $33.58 to $651.50; zero for type 11.

### Exports (`build_exports`, `generate.py:394-421`)

For IMP-A (15% of formal lines) and IMP-B (7.5%), an export of 10% to 40% of the line quantity, 15 to 900 days after entry, not later than 30 days before `as_of`, with `schedule_b` equal to the part's expected HTS. IMP-C has no exports.

### Ground truth kept out of client tables

- `et.drop(columns=["tariff_type", "program"])` (`generate.py:369`): the generator knows which row is IEEPA, but `entry_tariff` keeps only the HTS number, like real ACE data. The warehouse must find IEEPA by joining to the reference table.
- `pm.drop(columns=["popularity", "twin_of"])` (`generate.py:386`) and the importer column subset (`generate.py:387-388`) remove generator parameters (D017). Only `defect_log` holds the truth.

Why: if the answer leaked into the client tables, a check could read it and score 100% without testing anything.

### Determinism

One `random.Random(seed)` (`generate.py:190`) drives everything; every pandas `.sample` gets `random_state=rng.randint(...)` and the Poisson draw uses `np.random.default_rng(rng.randint(...))` (`generate.py:230`). No wall-clock time or unseeded randomness, so the same seed gives identical tables. `tests/test_synth.py::test_deterministic` generates twice and compares.

## Questions to expect

- "Your checks and generator share one rule set, so isn't 100% recall circular?" Yes for V06 and V08, and the README says so. The scores prove the checks are implemented correctly, not that they would find unknown defects in real data.
- "Why inject defects during generation instead of corrupting clean data afterwards?" So duty amounts stay consistent with what the fictional filer declared (an origin error really changes the IEEPA rate), which is what real errors look like.
- "Are statistical suffixes right for the description?" Not guaranteed (D011): a "WOMENS" variant can sit on a men's 10-digit line.
- Not modeled (D014): Section 232, IEEPA carve-outs, transshipment rates, FTZ entries, USMCA MPF exemption, per-year MPF values.

## Try it yourself

1. Set `MISSING_MID: 0.020` in `config/synth.yaml`, run `make synth warehouse validate`. Expect roughly double today's 472 MISSING_MID rows in `defect_log` and V02 recall still 1.000. Revert and rebuild.
2. In a shell (`PYTHONPATH=src .venv/bin/python`): `from synth.schedule import Schedule; from datetime import date; s = Schedule(); print(s.lines_for("JP", date(2025, 10, 1), False, 2.5))`. Predict 9903.02.73 at 12.5 before running; then try base rate 16.0 and predict 9903.02.72 at 0.0.
3. Change `seed` to any other number and rebuild through `make analytics docs`. The headline dollars move a little but the structure (paths, precision near 0.99) should hold. That is the test of whether conclusions depend on one lucky draw.
