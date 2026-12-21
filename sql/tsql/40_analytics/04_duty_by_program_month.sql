-- Transpiled from sql/duckdb/40_analytics/04_duty_by_program_month.sql by sqlglot 30.33.0 (read=duckdb, write=tsql).
-- Source uses STRFTIME; translated by sqlglot and run on Azure SQL.
DROP TABLE IF EXISTS marts.duty_by_program_month;

/* Analytics: duty by importer, duty program and entry month. Shows the three regimes of 2026 in one table: */
/* IEEPA ends in February, the Section 122 surcharge runs from late February to late July, and the two */
/* Section 301 actions start in late July, with Section 232 running underneath. */
SELECT
  *
INTO marts.duty_by_program_month
FROM (
  SELECT
    l.importer_id AS importer_id,
    t.duty_program AS duty_program,
    FORMAT(l.entry_date, 'yyyy-MM') AS entry_month,
    COUNT_BIG(*) AS tariff_rows,
    SUM(t.duty_amount) AS duty
  FROM marts.fct_entry_tariff AS t
  JOIN marts.fct_entry_line AS l
    ON l.entry_number = t.entry_number AND l.line_number = t.line_number
  GROUP BY
    l.importer_id,
    t.duty_program,
    FORMAT(l.entry_date, 'yyyy-MM')
) AS temp;
