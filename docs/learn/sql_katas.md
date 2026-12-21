# SQL katas

Fifteen exercises on this project's DuckDB warehouse (`data/warehouse.duckdb`, built by `make all`). **All entry-level data is synthetic.** Open a SQL shell with:

```bash
.venv/bin/python -c "import duckdb; duckdb.connect('data/warehouse.duckdb', read_only=True).sql('SHOW ALL TABLES').show()"
```

or use the DuckDB CLI or DBeaver. Tables: `raw.*` (as generated), `ref.*` (reference), `staging.*`, `marts.*` (see docs/data_dictionary.md). Try each kata before opening the solution. Expected row counts are for the committed seed and are tested: `tests/test_katas.py` runs every solution. The sample rows printed under some solutions were captured on the 2026-11-22 run and may differ from today's data.

Skills covered: joins across header, line and tariff (1, 2, 3, 5, 15); aggregation and CASE (4, 8, 9, 14); window functions (6, 7, 11); reconciliation (5, 10); anti-joins (12); date arithmetic (8, 13, 15).

## Kata 1: Lines and value per importer

Join `raw.entry_header` to `raw.entry_line` and return, per importer, the number of entries, the number of lines and the total entered value. Sort by entered value descending.

*Hint:* Count entries with `COUNT(DISTINCT ...)`, because the join repeats each header once per line.

<details><summary>Solution</summary>

```sql
SELECT
    h.importer_id,
    COUNT(DISTINCT h.entry_number) AS entries,
    COUNT(*)                       AS lines,
    SUM(l.entered_value)           AS entered_value
FROM raw.entry_header AS h
JOIN raw.entry_line   AS l ON l.entry_number = h.entry_number
GROUP BY h.importer_id
ORDER BY entered_value DESC;
```

Expected: 3 row(s). First rows:

| importer_id | entries | lines | entered_value |
|---|---|---|---|
| IMP-A | 4038 | 20000 | 420,742,747.00 |
| IMP-B | 3574 | 17504 | 365,082,780.00 |
| IMP-C | 2527 | 12505 | 259,317,813.00 |

</details>

## Kata 2: Isolate IEEPA duty from raw tariff rows

Using only `raw.entry_tariff` and `ref.ieepa_ch99`, total the IEEPA duty per importer. Watch out: some headings appear on several rows of the reference table (rate changes over time).

*Hint:* Deduplicate the reference headings before joining, or the join multiplies tariff rows. You need `raw.entry_header` for the importer.

<details><summary>Solution</summary>

```sql
WITH ieepa_headings AS (
    SELECT DISTINCT heading_digits FROM ref.ieepa_ch99
)
SELECT
    h.importer_id,
    SUM(t.duty_amount) AS ieepa_duty
FROM raw.entry_tariff AS t
JOIN ieepa_headings   AS r ON r.heading_digits = t.hts_number
JOIN raw.entry_header AS h ON h.entry_number = t.entry_number
GROUP BY h.importer_id
ORDER BY h.importer_id;
```

Expected: 3 row(s). First rows:

| importer_id | ieepa_duty |
|---|---|
| IMP-A | 24,935,804.18 |
| IMP-B | 36,292,298.93 |
| IMP-C | 17,981,823.93 |

</details>

## Kata 3: Stacked Chapter 99 lines

How many entry lines carry two or more IEEPA headings, by country of origin? (China stacked the fentanyl and reciprocal duties.)

*Hint:* Count IEEPA tariff rows per (entry, line) first, then join to the line for origin.

<details><summary>Solution</summary>

```sql
WITH per_line AS (
    SELECT entry_number, line_number, COUNT(*) AS ieepa_rows
    FROM marts.fct_entry_tariff
    WHERE is_ieepa
    GROUP BY entry_number, line_number
)
SELECT l.country_of_origin, COUNT(*) AS lines_with_stacked_ieepa
FROM per_line AS p
JOIN marts.fct_entry_line AS l USING (entry_number, line_number)
WHERE p.ieepa_rows >= 2
GROUP BY l.country_of_origin
ORDER BY lines_with_stacked_ieepa DESC;
```

Expected: 3 row(s). First rows:

| country_of_origin | lines_with_stacked_ieepa |
|---|---|
| CN | 5127 |
| IN | 672 |
| BR | 235 |

</details>

## Kata 4: Effective duty rate by origin

Return entered value, total duty and effective duty rate (total duty / entered value, as a percent with 2 decimals) by country of origin for entries dated inside the IEEPA window (`ref.params`).

*Hint:* Cross join the one-row `ref.params` table to use its dates.

<details><summary>Solution</summary>

```sql
SELECT
    l.country_of_origin,
    SUM(l.entered_value) AS entered_value,
    SUM(l.total_duty)    AS total_duty,
    ROUND(100 * SUM(l.total_duty) / SUM(l.entered_value), 2) AS effective_rate_pct
FROM marts.fct_entry_line AS l
CROSS JOIN ref.params AS p
WHERE l.entry_date BETWEEN p.ieepa_start AND p.ieepa_end
GROUP BY l.country_of_origin
ORDER BY effective_rate_pct DESC;
```

Expected: 10 row(s). First rows:

| country_of_origin | entered_value | total_duty | effective_rate_pct |
|---|---|---|---|
| CN | 135,505,226.00 | 75,462,049.06 | 55.69 |
| IN | 32,840,284.00 | 11,070,820.39 | 33.71 |
| BR | 11,046,203.00 | 3,681,812.56 | 33.33 |

</details>

## Kata 5: Header to line reconciliation

Find entries where the header duty total differs from the sum of the tariff rows by more than 5 cents. Return entry, header duty, line duty and the difference, largest difference first.

*Hint:* Aggregate the tariff rows to entry grain in a CTE, then compare.

<details><summary>Solution</summary>

```sql
WITH t AS (
    SELECT entry_number, SUM(duty_amount) AS line_duty
    FROM raw.entry_tariff
    GROUP BY entry_number
)
SELECT
    h.entry_number,
    h.header_total_duty,
    t.line_duty,
    t.line_duty - h.header_total_duty AS difference
FROM raw.entry_header AS h
JOIN t ON t.entry_number = h.entry_number
WHERE ABS(t.line_duty - h.header_total_duty) > 0.05
ORDER BY difference DESC;
```

Expected: 277 row(s). First rows:

| entry_number | header_total_duty | line_duty | difference |
|---|---|---|---|
| HL2-0112718-5 | 75,426.04 | 146,977.54 | 71,551.50 |
| CR5-0105327-5 | 69,383.66 | 116,003.04 | 46,619.38 |
| NB7-0104502-2 | 71,247.90 | 110,484.35 | 39,236.45 |

</details>

## Kata 6: Running total of IEEPA duty

For each importer, show IEEPA duty by entry month and a running total in month order.

*Hint:* `SUM(...) OVER (PARTITION BY ... ORDER BY ...)` on top of a grouped query.

<details><summary>Solution</summary>

```sql
SELECT
    importer_id,
    STRFTIME(entry_date, '%Y-%m') AS entry_month,
    SUM(ieepa_duty) AS ieepa_duty,
    SUM(SUM(ieepa_duty)) OVER (
        PARTITION BY importer_id
        ORDER BY STRFTIME(entry_date, '%Y-%m')
    ) AS running_ieepa_duty
FROM marts.fct_entry_line
WHERE ieepa_duty > 0
GROUP BY importer_id, STRFTIME(entry_date, '%Y-%m')
ORDER BY importer_id, entry_month;
```

Expected: 51 row(s). First rows:

| importer_id | entry_month | ieepa_duty | running_ieepa_duty |
|---|---|---|---|
| IMP-A | 2024-12 | 3,669.10 | 3,669.10 |
| IMP-A | 2025-01 | 34,117.15 | 37,786.25 |
| IMP-A | 2025-02 | 427,625.35 | 465,411.60 |

</details>

## Kata 7: Top 3 parts by IEEPA duty per importer

Return the three parts with the most IEEPA duty for each importer, with their description and rank.

*Hint:* `ROW_NUMBER()` in a CTE, then filter; DuckDB also supports `QUALIFY`.

<details><summary>Solution</summary>

```sql
WITH by_part AS (
    SELECT l.importer_id, l.part_number, p.description, SUM(l.ieepa_duty) AS ieepa_duty
    FROM marts.fct_entry_line AS l
    JOIN marts.dim_part AS p USING (importer_id, part_number)
    GROUP BY l.importer_id, l.part_number, p.description
),
ranked AS (
    SELECT *, ROW_NUMBER() OVER (PARTITION BY importer_id ORDER BY ieepa_duty DESC) AS rn
    FROM by_part
)
SELECT importer_id, rn AS rank, part_number, description, ieepa_duty
FROM ranked
WHERE rn <= 3
ORDER BY importer_id, rn;
```

Expected: 9 row(s). First rows:

| importer_id | rank | part_number | description | ieepa_duty |
|---|---|---|---|---|
| IMP-A | 1 | A00093-32 | BALL BEARING CERAMIC B229 | 1,734,110.38 |
| IMP-A | 2 | A00159-75 | STARTER MOTOR FRONT X856 | 1,257,662.00 |
| IMP-A | 3 | A00086-76 | BUMPER COVER LEFT R832 | 1,066,034.20 |

</details>

## Kata 8: Liquidation buckets

For entries with IEEPA duty, count entries and duty by liquidation bucket: `unliquidated`, `0-80 days`, `81-180 days`, `over 180 days` since liquidation (as of the analysis date).

*Hint:* Use `marts.fct_entry.days_since_liquidation`; a CASE with ordered conditions.

<details><summary>Solution</summary>

```sql
SELECT
    CASE
        WHEN liquidation_status <> 'LIQUIDATED' THEN 'unliquidated'
        WHEN days_since_liquidation <= 80  THEN '0-80 days'
        WHEN days_since_liquidation <= 180 THEN '81-180 days'
        ELSE 'over 180 days'
    END AS liquidation_bucket,
    COUNT(*)        AS entries,
    SUM(ieepa_duty) AS ieepa_duty
FROM marts.fct_entry
WHERE ieepa_duty > 0
GROUP BY liquidation_bucket
ORDER BY liquidation_bucket;
```

Expected: 4 row(s). First rows:

| liquidation_bucket | entries | ieepa_duty |
|---|---|---|
| 0-80 days | 746 | 16,365,348.35 |
| 81-180 days | 933 | 20,250,474.10 |
| over 180 days | 1345 | 28,280,961.26 |

</details>

## Kata 9: Parts filed under more than one HTS

List parts that were filed under more than one 10-digit HTS number, with the number of distinct codes and the codes themselves.

*Hint:* `GROUP BY ... HAVING COUNT(DISTINCT ...) > 1`; `STRING_AGG` to list them.

<details><summary>Solution</summary>

```sql
SELECT
    importer_id,
    part_number,
    COUNT(DISTINCT hts10) AS hts_codes,
    STRING_AGG(DISTINCT hts10, ', ') AS codes
FROM marts.fct_entry_line
GROUP BY importer_id, part_number
HAVING COUNT(DISTINCT hts10) > 1
ORDER BY hts_codes DESC, importer_id, part_number;
```

Expected: 18 row(s). First rows:

| importer_id | part_number | hts_codes | codes |
|---|---|---|---|
| IMP-A | A00048-88 | 2 | 8708806510, 8708990600 |
| IMP-A | A00124-33 | 2 | 7318158069, 7318145080 |
| IMP-A | A00133-78 | 2 | 7318141060, 7318160030 |

</details>

## Kata 10: Entered value vs invoice

Compare each line's entered value with its invoice line. Return lines where the difference exceeds 2 percent of the invoice value, plus any line with no matching invoice line. Show the percent difference.

*Hint:* LEFT JOIN so unmatched lines survive; test the NULL case explicitly.

<details><summary>Solution</summary>

```sql
SELECT
    l.entry_number,
    l.line_number,
    l.entered_value,
    i.invoice_value,
    ROUND(100 * (l.entered_value - i.invoice_value) / i.invoice_value, 2) AS pct_diff
FROM raw.entry_line AS l
LEFT JOIN raw.invoices AS i
       ON i.invoice_number = l.invoice_number
      AND i.invoice_line   = l.invoice_line
WHERE i.invoice_number IS NULL
   OR ABS(l.entered_value - i.invoice_value) > 0.02 * i.invoice_value
ORDER BY ABS(l.entered_value - i.invoice_value) DESC NULLS FIRST;
```

Expected: 592 row(s). First rows:

| entry_number | line_number | entered_value | invoice_value | pct_diff |
|---|---|---|---|---|
| CR5-0103858-1 | 3 | 158606 | 235,226.88 | -32.57 |
| NB7-0116617-4 | 3 | 238223 | 187,016.04 | 27.38 |
| NB7-0105225-9 | 7 | 262880 | 220,474.24 | 19.23 |

</details>

## Kata 11: Month-over-month change

For each importer, show monthly IEEPA duty, the previous month's value and the change, for months inside the collection window.

*Hint:* `LAG()` over the monthly series; filter with `ref.params`.

<details><summary>Solution</summary>

```sql
WITH m AS (
    SELECT importer_id, DATE_TRUNC('month', entry_date) AS month, SUM(ieepa_duty) AS ieepa_duty
    FROM marts.fct_entry_line
    GROUP BY importer_id, DATE_TRUNC('month', entry_date)
)
SELECT
    m.importer_id,
    m.month,
    m.ieepa_duty,
    LAG(m.ieepa_duty) OVER (PARTITION BY m.importer_id ORDER BY m.month) AS prev_month,
    m.ieepa_duty - LAG(m.ieepa_duty) OVER (PARTITION BY m.importer_id ORDER BY m.month) AS change
FROM m
CROSS JOIN ref.params AS p
WHERE m.month BETWEEN DATE_TRUNC('month', p.ieepa_start) AND p.ieepa_end
ORDER BY m.importer_id, m.month;
```

Expected: 39 row(s). First rows:

| importer_id | month | ieepa_duty | prev_month | change |
|---|---|---|---|---|
| IMP-A | 2025-02-01 | 427,625.35 | nan | nan |
| IMP-A | 2025-03-01 | 1,651,836.00 | 427,625.35 | 1,224,210.65 |
| IMP-A | 2025-04-01 | 2,871,829.50 | 1,651,836.00 | 1,219,993.50 |

</details>

## Kata 12: Missed USMCA claims (anti-join)

Find USMCA-eligible parts (per the part master) that were imported from Canada or Mexico at least once without the SPI `S` claim, and how many lines missed it. Use NOT EXISTS against the set of claimed lines rather than a filter on `spi_code`, to practice the pattern.

*Hint:* Correlated `NOT EXISTS` on (entry_number, line_number) with `spi_code = 'S'`.

<details><summary>Solution</summary>

```sql
SELECT
    l.importer_id,
    l.part_number,
    COUNT(*)         AS lines_without_claim,
    SUM(l.base_duty) AS base_duty_paid
FROM marts.fct_entry_line AS l
JOIN marts.dim_part AS p USING (importer_id, part_number)
WHERE p.usmca_eligible
  AND l.country_of_origin IN ('CA', 'MX')
  AND l.country_of_origin = p.origin_country
  AND NOT EXISTS (
        SELECT 1 FROM marts.fct_entry_line AS c
        WHERE c.entry_number = l.entry_number
          AND c.line_number  = l.line_number
          AND c.spi_code = 'S')
GROUP BY l.importer_id, l.part_number
ORDER BY base_duty_paid DESC;
```

Expected: 95 row(s). First rows:

| importer_id | part_number | lines_without_claim | base_duty_paid |
|---|---|---|---|
| IMP-C | C00012-93 | 61 | 169,068.22 |
| IMP-A | A00125-15 | 40 | 81,153.74 |
| IMP-C | C00075-97 | 31 | 61,881.38 |

</details>

## Kata 13: Protest deadlines in the next 60 days

List liquidated entries with IEEPA duty, no protest on file, whose 180-day protest deadline falls within 60 days after the analysis date. Show the deadline and days left.

*Hint:* Date arithmetic: `liquidation_date + INTERVAL 180 DAY`; days with `DATE_DIFF`.

<details><summary>Solution</summary>

```sql
SELECT
    e.entry_number,
    e.importer_id,
    e.ieepa_duty,
    CAST(e.liquidation_date + INTERVAL 180 DAY AS DATE) AS protest_deadline,
    DATE_DIFF('day', p.as_of_date, CAST(e.liquidation_date + INTERVAL 180 DAY AS DATE)) AS days_left
FROM marts.fct_entry AS e
CROSS JOIN ref.params AS p
WHERE e.ieepa_duty > 0
  AND e.liquidation_status = 'LIQUIDATED'
  AND NOT e.protest_filed
  AND e.liquidation_date + INTERVAL 180 DAY BETWEEN p.as_of_date AND p.as_of_date + INTERVAL 60 DAY
ORDER BY days_left, e.ieepa_duty DESC;
```

Expected: 511 row(s). First rows:

| entry_number | importer_id | ieepa_duty | protest_deadline | days_left |
|---|---|---|---|---|
| HL2-0105259-9 | IMP-B | 47,594.70 | 2026-11-25 | 3 |
| CR5-0112425-8 | IMP-C | 46,286.70 | 2026-11-25 | 3 |
| HL2-0105829-9 | IMP-B | 45,088.40 | 2026-11-25 | 3 |

</details>

## Kata 14: Pivot IEEPA duty by program and importer

One row per IEEPA program, one column per importer, values = IEEPA duty. Write it with conditional aggregation so it ports to any SQL dialect.

*Hint:* `SUM(CASE WHEN importer_id = 'IMP-A' THEN duty_amount ELSE 0 END)`.

<details><summary>Solution</summary>

```sql
SELECT
    t.ieepa_program,
    SUM(CASE WHEN l.importer_id = 'IMP-A' THEN t.duty_amount ELSE 0 END) AS imp_a,
    SUM(CASE WHEN l.importer_id = 'IMP-B' THEN t.duty_amount ELSE 0 END) AS imp_b,
    SUM(CASE WHEN l.importer_id = 'IMP-C' THEN t.duty_amount ELSE 0 END) AS imp_c,
    SUM(t.duty_amount) AS total
FROM marts.fct_entry_tariff AS t
JOIN marts.fct_entry_line   AS l USING (entry_number, line_number)
WHERE t.is_ieepa
GROUP BY t.ieepa_program
ORDER BY total DESC;
```

Expected: 8 row(s). First rows:

| ieepa_program | imp_a | imp_b | imp_c | total |
|---|---|---|---|---|
| FENTANYL_CN | 6,962,349.10 | 11,739,399.90 | 3,107,091.70 | 21,808,840.70 |
| RECIPROCAL_COUNTRY | 3,708,629.93 | 7,715,385.32 | 6,356,783.13 | 17,780,798.38 |
| RECIPROCAL_BASELINE | 4,778,993.10 | 7,480,088.80 | 3,814,204.60 | 16,073,286.50 |

</details>

## Kata 15: Drawback candidates by date-range join

For each export, count the import lines of the same importer and 8-digit HTS entered on or before the export date and no more than 5 years earlier, and the duty (base plus Section 301) on them. Return the 20 exports with the most candidate duty.

*Hint:* A join with a date-range condition; 5 years as `INTERVAL 5 YEAR`.

<details><summary>Solution</summary>

```sql
SELECT
    x.export_id,
    x.importer_id,
    x.hts8,
    x.export_date,
    COUNT(l.line_number)            AS candidate_import_lines,
    SUM(l.base_duty + l.s301_duty)  AS candidate_duty
FROM staging.stg_exports AS x
JOIN marts.fct_entry_line AS l
  ON l.importer_id = x.importer_id
 AND l.hts8 = x.hts8
 AND l.entry_date <= x.export_date
 AND l.entry_date >= x.export_date - INTERVAL 5 YEAR
WHERE l.entry_type = '01'
GROUP BY x.export_id, x.importer_id, x.hts8, x.export_date
ORDER BY candidate_duty DESC
LIMIT 20;
```

Expected: 20 row(s). First rows:

| export_id | importer_id | hts8 | export_date | candidate_import_lines | candidate_duty |
|---|---|---|---|---|---|
| XB002243 | IMP-B | 85167900 | 2026-07-18 | 1367 | 6,744,747.01 |
| XB001992 | IMP-B | 85167900 | 2026-07-30 | 1367 | 6,744,747.01 |
| XB002071 | IMP-B | 85167900 | 2026-10-22 | 1367 | 6,744,747.01 |

</details>
