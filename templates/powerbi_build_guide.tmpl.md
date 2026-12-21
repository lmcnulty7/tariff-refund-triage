# Power BI build guide: IEEPA refund triage

Rebuild the triage dashboard in Power BI Desktop (Windows) from `exports/powerbi/`. **All entry-level data is synthetic.** Every number to check against is at the end of this guide and in `exports/powerbi/expected_totals.json`.

## 1. Load the data

Get Data > Parquet (preferred; types are preserved) or Text/CSV, from `exports/powerbi/`. Load all ten tables. In Power Query:

- Set `entry_date`, `liquidation_date`, `deadline_date`, `date_key` to **Date**.
- Set `hts_number`, `part_key`, `line_key`, `entry_number`, `spi_code`, `country_code` to **Text** (CSV import otherwise drops leading zeros from HTS numbers such as `0901210020`).
- Set money columns (`entered_value`, `*_duty`, `duty_amount`) to **Fixed decimal number**.

| table | rows | grain |
|---|---:|---|
| fact_entry_line | {{pbi_rows_fact_entry_line}} | one entry summary line |
| fact_tariff_line | {{pbi_rows_fact_tariff_line}} | one HTS number on a line (Chapter 99 or base) |
| fact_refund | {{pbi_rows_fact_refund}} | one entry that carried IEEPA duty |
| dim_entry | {{pbi_rows_dim_entry}} | entry |
| dim_importer | {{pbi_rows_dim_importer}} | importer |
| dim_part | {{pbi_rows_dim_part}} | importer + part |
| dim_hts | {{pbi_rows_dim_hts}} | HTS number seen in the data |
| dim_country | {{pbi_rows_dim_country}} | country of origin |
| dim_date | {{pbi_rows_dim_date}} | day, 2024-01-01 to 2028-12-31 |
| dim_recovery_path | {{pbi_rows_dim_recovery_path}} | recovery path rule |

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
| Entered Value | {{pbi_entered_value}} |
| Total Duty | {{pbi_total_duty}} |
| Tariff Duty (must equal Total Duty) | {{pbi_tariff_duty}} |
| IEEPA Duty | {{pbi_ieepa_duty}} |
| Section 301 Duty | {{pbi_s301_duty}} |
| Base Duty | {{pbi_base_duty}} |
| Section 122 Duty | {{pbi_s122_duty}} |
| Section 301 Forced Labor Duty | {{pbi_s301fl_duty}} |
| Section 301 Brazil Duty | {{pbi_s301br_duty}} |
| Section 232 Duty | {{pbi_s232_duty}} |
| Refund Entries | {{pbi_refund_entries}} |

Refund Duty by recovery path:

{{pbi_refund_by_path_table}}

Refund Duty by importer:

{{pbi_refund_by_importer_table}}

If a total is off: check the HTS columns are Text (leading zeros), the money columns are decimal, and the `line_key` relationship is not duplicating tariff rows (Tariff Duty must equal Total Duty).

## Duty by program (for a stacked column chart by `dim_date[year_month]` and `fact_tariff_line[duty_program]`)

Use `SUM ( fact_tariff_line[duty_amount] )` with `duty_program` on the legend. `filing_kind` separates duty rows from the zero-duty exemption and cap headings of the 2026 programs. Expected totals:

{{pbi_duty_by_program_table}}
