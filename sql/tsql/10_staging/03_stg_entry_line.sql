-- Transpiled from sql/duckdb/10_staging/03_stg_entry_line.sql by sqlglot 30.33.0 (read=duckdb, write=tsql).
DROP TABLE IF EXISTS staging.stg_entry_line;

/* Staging: one row per entry summary line. Blank MIDs are normalized to NULL. */
SELECT
  *
INTO staging.stg_entry_line
FROM (
  SELECT
    entry_number AS entry_number,
    CAST(line_number AS INTEGER) AS line_number,
    part_number AS part_number,
    hts10 AS hts10,
    SUBSTRING(hts10, 1, 8) AS hts8,
    SUBSTRING(hts10, 1, 2) AS hts_chapter,
    UPPER(country_of_origin) AS country_of_origin,
    NULLIF(TRIM(mid), '') AS mid,
    CAST(entered_value AS NUMERIC(18, 2)) AS entered_value,
    NULLIF(TRIM(spi_code), '') AS spi_code,
    CAST(quantity AS BIGINT) AS quantity,
    unit AS unit,
    invoice_number AS invoice_number,
    CAST(invoice_line AS INTEGER) AS invoice_line
  FROM raw.entry_line
) AS temp;
