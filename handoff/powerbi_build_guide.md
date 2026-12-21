# Power BI build guide: IEEPA refund triage

Rebuild the triage dashboard in Power BI Desktop (Windows) from `exports/powerbi/`. **All entry-level data is synthetic.** Every number to check against is at the end of this guide and in `exports/powerbi/expected_totals.json`.

## 1. Load the data

Get Data > Parquet (preferred; types are preserved) or Text/CSV, from `exports/powerbi/`. Load all ten tables. In Power Query:

- Set `entry_date`, `liquidation_date`, `deadline_date`, `date_key` to **Date**.
- Set `hts_number`, `part_key`, `line_key`, `entry_number`, `spi_code`, `country_code` to **Text** (CSV import otherwise drops leading zeros from HTS numbers such as `0901210020`).
- Set money columns (`entered_value`, `*_duty`, `duty_amount`) to **Fixed decimal number**.

| table | rows | grain |
|---|---:|---|
| fact_entry_line | 59,252 | one entry summary line |
| fact_tariff_line | 120,670 | one HTS number on a line (Chapter 99 or base) |
| fact_refund | 3,808 | one entry that carried IEEPA duty |
| dim_entry | 11,994 | entry |
| dim_importer | 3 | importer |
| dim_part | 510 | importer + part |
| dim_hts | 174 | HTS number seen in the data |
| dim_country | 11 | country of origin |
| dim_date | 1,827 | day, 2024-01-01 to 2028-12-31 |
| dim_recovery_path | 9 | recovery path rule |

## 2. Model (Model view)

Create these relationships, all many-to-one, single direction (dimension filters fact):

| from (many) | to (one) | note |
|---|---|---|
| fact_entry_line[importer_id] | dim_importer[importer_id] | |
| fact_entry_line[entry_number] | dim_entry[entry_number] | |
| fact_entry_line[entry_date] | dim_date[date_key] | mark dim_date as date table |
| fact_entry_line[hts_number] | dim_hts[hts_number] | base HTS |
| fact_entry_line[country_code] | dim_country[country_code] | |
| fact_entry_line[part_key] | dim_part[part_key] | |
| fact_tariff_line[line_key] | fact_entry_line[line_key] | fact to fact via the unique line key; set direction to **Both** only if you need line filters on tariff rows, otherwise single |
| fact_tariff_line[hts_number] | dim_hts[hts_number] | **inactive**: activate with USERELATIONSHIP in program measures |
| fact_refund[importer_id] | dim_importer[importer_id] | |
| fact_refund[entry_number] | dim_entry[entry_number] | |
| fact_refund[path_id] | dim_recovery_path[path_id] | |
| fact_refund[deadline_date] | dim_date[date_key] | **inactive**: used for deadline-month visuals |

Mark `dim_date` as the date table (Table tools > Mark as date table > `date_key`). Hide all key columns in the fact tables.

Why the fact to fact relationship: `fact_tariff_line` is the 7501 reality (several HTS numbers per line). Line-level attributes such as origin and importer live on `fact_entry_line`, so tariff rows reach the dimensions through it.

## 3. Measures

Create a `_Measures` table (Enter data, one blank column) and add:

```DAX
Entered Value = SUM ( fact_entry_line[entered_value] )
Total Duty = SUM ( fact_entry_line[total_duty] )
IEEPA Duty = SUM ( fact_entry_line[ieepa_duty] )
Section 301 Duty = SUM ( fact_entry_line[s301_duty] )

Section 122 Duty = SUM ( fact_entry_line[s122_duty] )

Section 301 Forced Labor Duty = SUM ( fact_entry_line[s301fl_duty] )

Section 301 Brazil Duty = SUM ( fact_entry_line[s301br_duty] )

Section 232 Duty = SUM ( fact_entry_line[s232_duty] )

Wait For Class Phase Duty =
CALCULATE (
    [Refund Duty],
    dim_recovery_path[route] = "Wait for CAPE class phase"
)
Base Duty = SUM ( fact_entry_line[base_duty] )
IEEPA Share of Duty = DIVIDE ( [IEEPA Duty], [Total Duty] )
Effective Duty Rate = DIVIDE ( [Total Duty], [Entered Value] )

Refund Entries = COUNTROWS ( fact_refund )
Refund Duty = SUM ( fact_refund[ieepa_duty] )

CAPE Route Duty =
CALCULATE (
    [Refund Duty],
    dim_recovery_path[route] = "Claim in CAPE"
)

Due Within 90 Days =
CALCULATE (
    [Refund Duty],
    fact_refund[days_remaining] >= 0,
    fact_refund[days_remaining] <= 90
)

Due Within 30 Days =
CALCULATE (
    [Refund Duty],
    fact_refund[days_remaining] >= 0,
    fact_refund[days_remaining] <= 30
)

Entries With DQ Flags =
CALCULATE ( [Refund Entries], fact_refund[dq_review_flags] <> BLANK () )

Held Up By Filing Errors =
CALCULATE ( [Refund Duty], fact_refund[dq_review_flags] <> BLANK () )

Refund Duty by Deadline Month =
CALCULATE (
    [Refund Duty],
    USERELATIONSHIP ( fact_refund[deadline_date], dim_date[date_key] )
)

Cumulative Refund by Deadline =
VAR d = MAX ( dim_date[date_key] )
RETURN
    CALCULATE (
        [Refund Duty],
        USERELATIONSHIP ( fact_refund[deadline_date], dim_date[date_key] ),
        dim_date[date_key] <= d,
        REMOVEFILTERS ( dim_date )
    )

Tariff Duty = SUM ( fact_tariff_line[duty_amount] )

IEEPA Duty by Program =
CALCULATE (
    [Tariff Duty],
    fact_tariff_line[duty_program] = "IEEPA"
)

Duty by Chapter 99 Number =
CALCULATE (
    [Tariff Duty],
    USERELATIONSHIP ( fact_tariff_line[hts_number], dim_hts[hts_number] )
)

USMCA Claimed Lines = CALCULATE ( COUNTROWS ( fact_entry_line ), fact_entry_line[spi_code] = "S" )
USMCA Eligible Lines =
CALCULATE (
    COUNTROWS ( fact_entry_line ),
    dim_part[usmca_eligible] = TRUE (),
    dim_country[usmca_partner] = TRUE ()
)
USMCA Utilization = DIVIDE ( [USMCA Claimed Lines], [USMCA Eligible Lines] )
```

`USMCA Utilization` here counts every claimed line over every eligible-part line from Canada or Mexico, so it differs slightly from the Python figure, which also requires the declared origin to equal the part master origin. That gap is a good discussion point.

## 4. Pages

1. **Action list.** Cards: IEEPA Duty, Due Within 90 Days, Held Up By Filing Errors (the same three numbers as the static summary). Column chart: `dim_date[year_month]` by `Refund Duty by Deadline Month`, legend `dim_recovery_path[route]` (four routes: Claim in CAPE, File protest, File at CIT, Review filing first). Table: `fact_refund` sorted by `deadline_bucket` ascending then `ieepa_duty` descending (deadline first, dollars second, the same rule as `outputs/refund_action_list.csv`), showing `dim_importer[importer_name]`, `route`, `deadline_date`, `days_remaining`, `issue`. Show company names and routes, not `importer_id` or `path_id`. Slicers: importer name, route, deadline bucket.
2. **Where the duty came from.** Column chart `dim_date[year_month]` by `IEEPA Duty` (filter `in_ieepa_window` to compare); bar of `fact_tariff_line[ieepa_program]` by `IEEPA Duty by Program`; matrix of `dim_country` by importer with `IEEPA Duty` and `Effective Duty Rate`.
3. **USMCA and drawback.** Card `USMCA Utilization`; table of USMCA-eligible lines without `spi_code`. For drawback, load `exports/powerbi/fact_drawback.csv` (one row per shipment and import line; relate `line_key` to `fact_entry_line`) and slice by `method` and `claim_status`.
4. **Rules.** Table of `dim_recovery_path` (evaluation order, label, action, confidence, source_url) so a reviewer sees the logic behind each path.

Conditional formatting: `days_remaining` background red at 30 or below, amber at 90 or below.

## 5. Expected totals (check before you build visuals)

| check | expected |
|---|---:|
| Entered Value | 1,238,407,761.00 |
| Total Duty | 258,474,431.28 |
| Tariff Duty (must equal Total Duty) | 258,474,431.28 |
| IEEPA Duty | 79,209,927.04 |
| Section 301 Duty | 78,400,253.17 |
| Base Duty | 54,261,836.06 |
| Section 122 Duty | 10,063,510.40 |
| Section 301 Forced Labor Duty | 10,523,336.51 |
| Section 301 Brazil Duty | 1,076,073.00 |
| Section 232 Duty | 24,939,495.10 |
| Refund Entries | 3,808 |

Refund Duty by recovery path:

| path_id | IEEPA duty |
|---|---:|
| CLASS_MEMBER_CAPE_PHASE_3 | 29,202,472.73 |
| CAPE_PHASE_3_CIT_PLAINTIFF | 24,943,032.38 |
| CAPE_PHASE_1_RECENT_LIQ | 16,616,098.44 |
| CAPE_PHASE_1 | 7,631,621.97 |
| REVIEW_OUTSIDE_WINDOW | 505,323.15 |
| CAPE_AFTER_PROTEST_WITHDRAWAL | 311,378.37 |

Refund Duty by importer:

| importer_id | IEEPA duty |
|---|---:|
| IMP-A | 24,935,804.18 |
| IMP-B | 36,292,298.93 |
| IMP-C | 17,981,823.93 |

If a total is off: check the HTS columns are Text (leading zeros), the money columns are decimal, and the `line_key` relationship is not duplicating tariff rows (Tariff Duty must equal Total Duty).

## Duty by program (for a stacked column chart by `dim_date[year_month]` and `fact_tariff_line[duty_program]`)

Use `SUM ( fact_tariff_line[duty_amount] )` with `duty_program` on the legend. `filing_kind` separates duty rows from the zero-duty exemption and cap headings of the 2026 programs. Expected totals:

| duty_program | duty |
|---|---:|
| IEEPA | 79,209,927.04 |
| SECTION_301 | 78,400,253.17 |
| BASE | 54,261,836.06 |
| SECTION_232_METALS | 12,781,038.75 |
| SECTION_232_AUTO_PARTS | 12,158,456.35 |
| SECTION_301_FL | 10,523,336.51 |
| SECTION_122 | 10,063,510.40 |
| SECTION_301_BR | 1,076,073.00 |
