-- Transpiled from sql/duckdb/40_analytics/01_ieepa_by_program_month.sql by sqlglot 30.33.0 (read=duckdb, write=tsql).
-- Source uses STRFTIME; translated by sqlglot and run on Azure SQL.
DROP TABLE IF EXISTS marts.ieepa_by_program_month;

/* Analytics: IEEPA duty by importer, IEEPA program and entry month (feeds the trend chart). */
SELECT
  *
INTO marts.ieepa_by_program_month
FROM (
  SELECT
    l.importer_id AS importer_id,
    t.ieepa_program AS ieepa_program,
    FORMAT(l.entry_date, 'yyyy-MM') AS entry_month,
    COUNT_BIG(*) AS tariff_lines,
    SUM(t.duty_amount) AS ieepa_duty
  FROM marts.fct_entry_tariff AS t
  JOIN marts.fct_entry_line AS l
    ON l.entry_number = t.entry_number AND l.line_number = t.line_number
  WHERE
    t.is_ieepa <> 0
  GROUP BY
    l.importer_id,
    t.ieepa_program,
    FORMAT(l.entry_date, 'yyyy-MM')
) AS temp;
