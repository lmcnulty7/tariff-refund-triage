# Alteryx build guide: IEEPA refund triage pipeline

Rebuild the triage pipeline tool by tool in Alteryx Designer. Inputs are the synthetic source tables (export them once with `make all`; they are in `data/synthetic/*.parquet`, or use the CSVs in `exports/powerbi/` where noted) and the reference table `data/reference/ieepa_ch99.csv`. **All entry-level data is synthetic.** After each step, compare the record count in the Results window with the expected count.

Tip: if your Alteryx version cannot read parquet, run once in Python: `python -c "import pandas as pd; [pd.read_parquet(f'data/synthetic/{t}.parquet').to_csv(f'{t}.csv', index=False) for t in ['entry_header','entry_line','entry_tariff']]"`.

## Workflow

| # | Tool | Configuration | Expected records |
|---|---|---|---:|
| 1 | Input Data | `entry_header.csv`; set `entry_number` String, `entry_date` and `liquidation_date` Date | 10,139 |
| 2 | Input Data | `entry_line.csv`; `hts10` as String (keep leading zeros) | 50,009 |
| 3 | Input Data | `entry_tariff.csv`; `hts_number` as String, `duty_amount` Double | 86,064 |
| 4 | Input Data | `ieepa_ch99.csv` | 171 |
| 5 | Formula (on 4) | `heading_digits = Replace([heading], ".", "")` | 171 |
| 6 | Unique (on 5) | unique on `heading_digits`. Some headings have several rows (rate changes over time); joining without this step duplicates tariff rows | U: 166 |
| 7 | Join (3 with 6) | `entry_tariff.hts_number` = `heading_digits` | J: 21,558; L: 64,506 |
| 8 | Summarize (on 7 J) | group by `entry_number`; sum `duty_amount` as `ieepa_duty` | 3,817 |
| 9 | Filter (on 8) | `[ieepa_duty] > 0` (drops entries whose only IEEPA rows are 0% exemption headings) | T: 3,808 |
| 10 | Join (9 with 1) | on `entry_number` | J: 3,808 |
| 11 | Text Input | one row: `as_of_date = 2026-11-22`, `ieepa_start = 2025-02-04`, `ieepa_end = 2026-02-23` | 1 |
| 12 | Append Fields (11 onto 10) | | 3,808 |
| 13 | Formula (on 12) | `days_since_liq = IF IsNull([liquidation_date]) THEN Null() ELSE DateTimeDiff([as_of_date],[liquidation_date],"days") ENDIF` | 3,808 |
| 14 | Input Data + Join | `importer.csv` (or `exports/powerbi/dim_importer.csv`) on `importer_id` to bring `cit_action_filed` | 3,808 |
| 15 | Formula (on 14) | `path_id`, see expression below | 3,808 |
| 16 | Formula | `deadline_date`, see expression below; `days_remaining = DateTimeDiff([deadline_date],[as_of_date],"days")` | 3,808 |
| 17 | Summarize | group by `path_id`; count; sum `ieepa_duty` | 7 |
| 18 | Formula | `route` and `deadline_bucket`, see expressions below | 3,808 |
| 19 | Sort + Record ID + Output Data | sort by `deadline_bucket` ascending, then `ieepa_duty` descending; Record ID as `rank`; write `ieepa_action_list.xlsx` | 3,808 |

Liquidated entries among the 3,808: 3,024.

### Step 15 expression (first match wins, same order as `config/refund_rules.yaml`)

```
IF [entry_date] < [ieepa_start] OR [entry_date] > [ieepa_end] THEN "REVIEW_OUTSIDE_WINDOW"
ELSEIF [liquidation_status] IN ("UNLIQUIDATED","EXTENDED","SUSPENDED") THEN "CAPE_PHASE_1"
ELSEIF [days_since_liq] <= 80 AND ![protest_filed] THEN "CAPE_PHASE_1_RECENT_LIQ"
ELSEIF [days_since_liq] <= 80 AND [protest_filed] THEN "CAPE_AFTER_PROTEST_WITHDRAWAL"
ELSEIF [cit_action_filed] THEN "CAPE_PHASE_3_CIT_PLAINTIFF"
ELSEIF [days_since_liq] <= 180 AND ![protest_filed] THEN "PROTEST"
ELSE "CIT_LITIGATION"
ENDIF
```

### Step 16 expression

```
IF [path_id] IN ("CAPE_PHASE_1_RECENT_LIQ","CAPE_AFTER_PROTEST_WITHDRAWAL") THEN DateTimeAdd([liquidation_date],80,"days")
ELSEIF [path_id] = "PROTEST" THEN DateTimeAdd([liquidation_date],180,"days")
ELSEIF [path_id] = "CIT_LITIGATION" THEN DateTimeAdd([entry_date],730,"days")
ELSEIF [path_id] = "REVIEW_OUTSIDE_WINDOW" AND !IsNull([liquidation_date]) THEN DateTimeAdd([liquidation_date],180,"days")
ELSE Null()
ENDIF
```

### Step 18 expressions

The ranking is deadline first, dollars second: an entry due tomorrow must never rank below one due in 15 days, however large the second refund is. The number prefix makes a plain text sort give the right order.

```
route:
IF StartsWith([path_id], "CAPE") THEN "Claim in CAPE"
ELSEIF [path_id] = "PROTEST" THEN "File protest"
ELSEIF [path_id] = "CIT_LITIGATION" THEN "File at CIT"
ELSE "Review filing first"
ENDIF

deadline_bucket:
IF IsNull([days_remaining]) THEN "5: no deadline yet"
ELSEIF [days_remaining] < 0 THEN "6: deadline passed"
ELSEIF [days_remaining] <= 7 THEN "1: due within 7 days"
ELSEIF [days_remaining] <= 30 THEN "2: due in 8 to 30 days"
ELSEIF [days_remaining] <= 90 THEN "3: due in 31 to 90 days"
ELSE "4: due in over 90 days"
ENDIF
```

The top rows of the output must match `outputs/refund_action_list.csv` (same `rank`, `entry_number` order).

## Expected output of step 17

| path_id | entries | IEEPA duty |
|---|---:|---:|
| CAPE_AFTER_PROTEST_WITHDRAWAL | 13 | 193,193.90 |
| CAPE_PHASE_1 | 661 | 13,931,117.83 |
| CAPE_PHASE_1_RECENT_LIQ | 731 | 16,169,090.65 |
| CAPE_PHASE_3_CIT_PLAINTIFF | 841 | 22,088,386.51 |
| CIT_LITIGATION | 870 | 16,346,141.35 |
| PROTEST | 515 | 9,976,673.65 |
| REVIEW_OUTSIDE_WINDOW | 177 | 505,323.15 |

These match `outputs/refund_summary.csv` summed over importers. If they do not: check step 6 (duplicate headings inflate duty), the String type on HTS fields, and that `protest_filed` and `cit_action_filed` are Boolean.

## Extensions to practice

- Add a second branch from step 7 L output: Filter `Left([hts_number],6) = "990388"` to total Section 301 duty, which is **not** refundable under the ruling.
- Rebuild validation check V03 (origin vs part master) with a Join of `entry_line` to `part_master` on `part_number` and a Filter `[country_of_origin] != [origin_country]`.
- Replace the hard-coded expression in step 15 with a rules table and a Find Replace or Dynamic Rename approach, mirroring the YAML in this repo.
