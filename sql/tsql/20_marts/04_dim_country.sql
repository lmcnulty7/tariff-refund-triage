-- Transpiled from sql/duckdb/20_marts/04_dim_country.sql by sqlglot 30.33.0 (read=duckdb, write=tsql).
DROP TABLE IF EXISTS marts.dim_country;

/* Dimension: country of origin with the trade program context used in the analysis. */
SELECT
  *
INTO marts.dim_country
FROM (
  SELECT
    c.country_code AS country_code,
    c.country_name AS country_name,
    CASE WHEN c.country_code IN ('CA', 'MX') THEN CAST(1 AS BIT) ELSE CAST(0 AS BIT) END AS usmca_partner,
    CASE WHEN c.country_code = 'CN' THEN CAST(1 AS BIT) ELSE CAST(0 AS BIT) END AS section_301_country
  FROM ref.country AS c
) AS temp;
