# 03 Warehouse and SQL: `src/warehouse` and `sql/duckdb/10_staging`, `20_marts`

> **Dated figures.** This walkthrough was written on the 2026-11-22 run (git tag `v1-2026-11-22`). Tariff rows are now classified by reference table (`ref.stack_ch99`) as well as by the IEEPA table, and the line and entry facts carry a duty column per 2026 program; see 08_tariff_stack.md. Current figures are in the README and `outputs/metrics.json`.

## What this module does

- Builds `data/warehouse.duckdb` from scratch: `raw` (synthetic parquet as-is), `ref` (researched reference data and parameters), `staging` (typed, cleaned, IEEPA flagged), `marts` (dimensions and three facts at tariff, line and entry grain).
- Python only loads inputs; every transform is a numbered `.sql` file run in name order, so the same logic transpiles to T-SQL in `sql/tsql/` for SQL Server or Fabric.
- IEEPA duty is identified the way it must be on real ACE data: by joining each reported Chapter 99 number to the researched reference table, not by a label in the data.

## `src/warehouse/build.py`

**What it does.** `build()` (`build.py:65-78`) deletes the old file (`path.unlink(missing_ok=True)`, line 66), creates four schemas, loads eight raw tables, loads reference data, runs `10_staging` then `20_marts`, and returns row counts.

**Key lines.**

- `CREATE OR REPLACE TABLE raw.{t} AS SELECT * FROM read_parquet(?)` (`build.py:71`): DuckDB reads parquet directly, with the path passed as a bound parameter.
- `run_sql_dir` (`build.py:26-31`): `sorted(glob("*.sql"))`, so the `01_`, `02_` prefixes set execution order. Dimensions build before facts; `fct_entry_line` (07) needs `fct_entry_tariff` (06).
- `load_reference` (`build.py:34-62`):
  - `ref.params` (lines 37-39): a one-row table with `as_of_date`, `ieepa_start`, `ieepa_end` from `refund_rules.yaml`. SQL never hard-codes the analysis date; it cross joins `ref.params`.
  - `ref.ieepa_ch99` (lines 40-48): adds `heading_digits` (dots removed, to match `entry_tariff.hts_number`) and `end_date_inclusive = end_date - 1 day` (line 46).
  - `ref.ieepa_synth_schedule`, `ref.hts`, `ref.country` (lines 49-62).
- `connect(path, read_only)` (`build.py:22-23`) is reused by validation, analytics and the app; the app opens read-only.

**Why it is built this way.** D019: if the transforms lived in pandas they could not move to SQL Server. Keeping inputs in Python and logic in SQL is the split a trade analytics team would want for a later Azure SQL or Fabric deployment. Rebuilding from zero each time means no stale tables survive a schema change.

**End date, exclusive vs inclusive (D008).** CSMS 67834313 says IEEPA duties stop for goods entered on or after 2026-02-24. The reference table stores `end_date = 2026-02-24`, the first day a heading no longer applied (exclusive), because that is how the source states it. Checks that use `BETWEEN` need the last day it did apply, so the warehouse adds `end_date_inclusive = 2026-02-23`. The generator schedule (`config/ieepa_synth_schedule.csv`) is already inclusive. Mixing the two conventions is a classic off-by-one; naming the column `end_date_inclusive` makes the convention visible in every query that uses it.

## Staging (`sql/duckdb/10_staging/`)

| file | table | grain | rows | what it does |
|---|---|---|---:|---|
| `01_stg_importer.sql` | `stg_importer` | importer | 3 | renames `name` to `importer_name`, casts `cit_action_filed` and date |
| `02_stg_entry_header.sql` | `stg_entry_header` | entry (7501 header) | 10,139 | casts dates and booleans, `UPPER(liquidation_status)`, money to `DECIMAL(18, 2)` |
| `03_stg_entry_line.sql` | `stg_entry_line` | entry + line | 50,009 | derives `hts8` and `hts_chapter` with `SUBSTRING`, `NULLIF(TRIM(mid), '')` and the same for `spi_code` |
| `04_stg_entry_tariff.sql` | `stg_entry_tariff` | entry + line + tariff_seq | 86,064 | flags `is_chapter99` and `is_ieepa` |
| `05_stg_part_master.sql` | `stg_part_master` | importer + part | 510 | casts, uppercases origin |
| `06_stg_invoices.sql` | `stg_invoices` | invoice + invoice line | 49,713 | casts |
| `07_stg_exports.sql` | `stg_exports` | export | 2,661 | derives `hts8` from `schedule_b` |

**Why `NULLIF(TRIM(x), '')`** (`03_stg_entry_line.sql:11`, `13`): a blank and a NULL mean the same thing (no MID, no SPI claim). Normalizing once means every later check can use `IS NULL`.

**Why DECIMAL for money.** Floats drift when summed across 86,064 rows; `DECIMAL(18, 2)` keeps cents exact, so the reconciliation test can compare tariff, line and entry totals to the cent.

### The IEEPA join (`04_stg_entry_tariff.sql:11-22`)

```sql
CASE WHEN r.heading_digits IS NOT NULL THEN TRUE ELSE FALSE END AS is_ieepa,
r.program AS ieepa_program,
...
FROM raw.entry_tariff AS t
LEFT JOIN (
    SELECT heading_digits, MIN(program) AS program
    FROM ref.ieepa_ch99
    GROUP BY heading_digits
) AS r ON r.heading_digits = t.hts_number;
```

- **LEFT JOIN**: every tariff row survives; only matched ones get `is_ieepa = TRUE`.
- **GROUP BY heading_digits first**: the reference table has 171 rows but 166 distinct headings, because some headings have several rows over time (9903.01.10 at 25% then 35%, 9903.01.63 across three China periods, 9903.01.25 for both the baseline and China after 2025-05-14). Joining to the raw table would duplicate those tariff rows and double count duty. `tests/test_warehouse.py::test_row_counts_preserved` guards this.
- **`MIN(program)`** picks one label per heading. For 9903.01.25 that is `RECIPROCAL_BASELINE`, so China's 10% after 2025-05-14 is labeled baseline. The dollars are right; only the program label is coarse.
- **Why a join and not a label.** The generator dropped its own `tariff_type` column (`src/synth/generate.py:369`). Real ACE entry summary data lists HTS numbers and amounts, nothing that says "IEEPA". The reference table is the single place that defines which headings count, including 0% exemption headings such as 9903.02.79 (Korea, 66 tariff rows) per D012. Update the table and every downstream number follows.

## Marts (`sql/duckdb/20_marts/`)

| file | table | grain | rows | note |
|---|---|---|---:|---|
| `01_dim_importer.sql` | `dim_importer` | importer | 3 | pass-through |
| `02_dim_part.sql` | `dim_part` | importer + part | 510 | pass-through: description, approved classification, origin, USMCA support |
| `03_dim_hts.sql` | `dim_hts` | HTS number used | 143 | description from `ref.hts`, else the IEEPA table, else a label; `duty_program` BASE, SECTION_301, OTHER_CH99 or IEEPA program |
| `04_dim_country.sql` | `dim_country` | country | 11 | `usmca_partner`, `section_301_country` flags |
| `05_dim_date.sql` | `dim_date` | day | 2,192 | `generate_series` 2024-01-01 to 2029-12-31; `in_ieepa_window` true on 385 days |
| `06_fct_entry_tariff.sql` | `fct_entry_tariff` | entry + line + tariff_seq | 86,064 | `duty_program`: IEEPA, SECTION_301 (`990388` prefix), OTHER_CH99, BASE |
| `07_fct_entry_line.sql` | `fct_entry_line` | entry + line | 50,009 | header context plus duty split by program |
| `08_fct_entry.sql` | `fct_entry` | entry | 10,139 | totals, `days_since_liquidation`, reconciliation flag |

**`fct_entry_line` (`07_fct_entry_line.sql:3-15`, `41-43`).** A CTE pivots tariff rows to one row per line with conditional sums:

```sql
SUM(CASE WHEN duty_program = 'IEEPA' THEN duty_amount ELSE 0 END) AS ieepa_duty,
COUNT(CASE WHEN duty_program = 'IEEPA' THEN 1 END)                AS ieepa_line_count
```

Then `stg_entry_line JOIN stg_entry_header` (inner: every line has a header) `LEFT JOIN duty` with `COALESCE(..., 0)`, so a line with no tariff rows would still appear with zero duty. `ieepa_line_count` is what V06 uses to spot lines with no IEEPA heading.

**`fct_entry` (`08_fct_entry.sql`).** Aggregates lines per entry, joins the header and importer (for `cit_action_filed`), and `CROSS JOIN ref.params` to compute:

```sql
CASE WHEN h.liquidation_date IS NOT NULL
     THEN DATE_DIFF('day', h.liquidation_date, p.as_of_date) END AS days_since_liquidation
```

and `header_line_mismatch` when line duty differs from header duty by more than $0.05 or value by more than $0.50 (`08_fct_entry.sql:42-44`). 293 entries mismatch, all of them entries with an injected duplicate line, because duplicates were appended after header totals were struck.

**Why three fact grains.** The 7501 reality is several HTS numbers per line (tariff grain). Most analysis is per line (origin, part, value). Recovery paths are per entry (liquidation and protest are entry-level events). Each grain lives in its own table, and `tests/test_warehouse.py::test_duty_reconciles_across_grains` proves the three sum to the same total ($190,496,458.20).

## `src/warehouse/transpile.py`

**What it does.** First it renders the refund rules as SQL (`analytics/triage_sql.py` writes `sql/duckdb/35_triage/01_refund_triage.sql` from `refund_rules.yaml`). Then, for each file under `sql/duckdb/`, it parses the DuckDB SQL with sqlglot, patches each statement for SQL Server (`tsql_fixes`, `transpile.py:48-57`), generates T-SQL (`transpile_file`, `transpile.py:60-70`) and writes it to the same relative path under `sql/tsql/`, with a header.

**Key lines.**
- `_Collector` (`transpile.py:27-33`) is a logging handler attached to the `sqlglot` logger during the call, so sqlglot's own "unsupported" warnings are captured and written into the file header.
- `tsql_fixes` and `_value_boolean` (`transpile.py:36-57`): `CREATE OR REPLACE TABLE` gets a `DROP TABLE IF EXISTS` in front (T-SQL has no OR REPLACE for tables, and the `SELECT INTO` sqlglot emits fails if the table exists); `TRUE`/`FALSE` used as a value becomes `CAST(1 AS BIT)` (sqlglot wrote `(1 = 1)`, a predicate, which T-SQL rejects as a value); `date + INTERVAL n DAY` becomes `DATEADD(DAY, n, date)`.
- `REVIEW_MARKERS` (`transpile.py:24`) still notes DuckDB-specific functions in the header; when `sql/tsql_overrides/` holds a hand-tuned file for the same path, the header says Azure SQL runs that one instead.

**Parsing is not running.** `tests/test_tsql.py` parses every T-SQL file and checks one output per source, which proves syntax only. Running the files on Azure SQL (`scripts/azure_up.sh`, [../azure_deployment.md](../azure_deployment.md)) is what found the problems above, each with a real error number (Msg 2714, 156, 102, 155; DECISIONS.md D050). Two files needed more than the generic fixes and have hand-tuned versions: `20_marts/05_dim_date.sql` (SQL Server's `GENERATE_SERIES` counts integers, not dates, and `DATEPART` has no `ISODOW`) and `30_validation/06_ch99_missing.sql` (no `STRING_AGG(DISTINCT ...)`; sqlglot dropped the DISTINCT with a warning). The test now also fails if a rejected construct reappears in a file that runs on Azure. After that, the whole build runs in Azure SQL and 41 reconciled figures match the local run to the cent. Stated plainly: the transpile is a head start; execution on the target proves it.

## Questions to expect

- "Why DuckDB?" In-process, no server, reads parquet natively, fast columnar aggregation, and close enough to ANSI SQL to transpile.
- "Why not one wide table?" Grain discipline: mixing tariff and line grain would double count line value.
- "What if CBP adds a heading?" Add a row to `ieepa_ch99.csv` with its source; `is_ieepa` and every total follow on the next build.
- "Why does V07 need `end_date_inclusive` but the staging join ignores dates?" Staging answers "is this an IEEPA heading at all?" V07 answers "was it reported inside its window?"

## Try it yourself

1. Remove the `GROUP BY` subquery in `04_stg_entry_tariff.sql` and join `ref.ieepa_ch99` directly. Run `make warehouse` and `make test`. Predict which test fails (`test_row_counts_preserved`) and by roughly how many rows (tariff rows on 9903.01.10, .24, .25 and .63 multiply). Revert.
2. In `08_fct_entry.sql`, change the $0.05 duty tolerance to 0. Run `make warehouse` and count `header_line_mismatch`. If it stays at 293, the money columns reconcile exactly once cast to DECIMAL.
3. Write a query that returns IEEPA duty by `ieepa_program` from `marts.fct_entry_tariff` and check it sums to $79,209,927.04.
