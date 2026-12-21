-- Hand-tuned T-SQL for sql/duckdb/20_marts/05_dim_date.sql (runs on Azure SQL in place of sql/tsql/ version).
-- Why: sqlglot keeps DuckDB's GENERATE_SERIES(date, date, INTERVAL 1 DAY), but SQL Server's GENERATE_SERIES
-- only counts integers, and DATEPART has no ISODOW. Fix: count days from 2024-01-01 and add them with DATEADD;
-- ISO weekday from the day count since 1900-01-01, which was a Monday (Monday = 1 ... Sunday = 7, as in DuckDB).
/* Dimension: calendar date covering entry, liquidation and deadline dates. */
DROP TABLE IF EXISTS marts.dim_date;

SELECT
  g.d AS date_key,
  DATEPART(YEAR, g.d) AS year,
  DATEPART(QUARTER, g.d) AS quarter,
  DATEPART(MONTH, g.d) AS month,
  FORMAT(g.d, 'yyyy-MM') AS year_month,
  DATEDIFF(DAY, CAST('1900-01-01' AS DATE), g.d) % 7 + 1 AS iso_weekday,
  CASE WHEN g.d BETWEEN p.ieepa_start AND p.ieepa_end THEN CAST(1 AS BIT) ELSE CAST(0 AS BIT) END AS in_ieepa_window
INTO marts.dim_date
FROM (
  SELECT CAST(DATEADD(DAY, s.value, CAST('2024-01-01' AS DATE)) AS DATE) AS d
  FROM GENERATE_SERIES(0, DATEDIFF(DAY, CAST('2024-01-01' AS DATE), CAST('2029-12-31' AS DATE))) AS s
) AS g
CROSS JOIN ref.params AS p;
