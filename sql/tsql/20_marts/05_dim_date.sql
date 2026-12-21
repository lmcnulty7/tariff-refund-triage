-- Transpiled from sql/duckdb/20_marts/05_dim_date.sql by sqlglot 30.33.0 (read=duckdb, write=tsql).
-- Not run as is: Azure SQL runs the hand-tuned sql/tsql_overrides/20_marts/05_dim_date.sql instead.
DROP TABLE IF EXISTS marts.dim_date;

/* Dimension: calendar date covering entry, liquidation and deadline dates. */
SELECT
  *
INTO marts.dim_date
FROM (
  SELECT
    CAST(d AS DATE) AS date_key,
    DATEPART(YEAR, d) AS year,
    DATEPART(QUARTER, d) AS quarter,
    DATEPART(MONTH, d) AS month,
    FORMAT(d, 'yyyy-MM') AS year_month,
    DATEPART(ISODOW, d) AS iso_weekday,
    CASE
      WHEN CAST(d AS DATE) BETWEEN (
        SELECT
          ieepa_start
        FROM ref.params
      ) AND (
        SELECT
          ieepa_end
        FROM ref.params
      )
      THEN CAST(1 AS BIT)
      ELSE CAST(0 AS BIT)
    END AS in_ieepa_window
  FROM GENERATE_SERIES(CAST('2024-01-01' AS DATE), CAST('2029-12-31' AS DATE), INTERVAL '1' DAY) AS g(d)
) AS temp;
