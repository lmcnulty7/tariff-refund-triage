-- Transpiled from sql/duckdb/10_staging/02_stg_entry_header.sql by sqlglot 30.33.0 (read=duckdb, write=tsql).
DROP TABLE IF EXISTS staging.stg_entry_header;

/* Staging: one row per entry summary (CBP Form 7501 header). */
SELECT
  *
INTO staging.stg_entry_header
FROM (
  SELECT
    entry_number AS entry_number,
    entry_type AS entry_type,
    importer_id AS importer_id,
    importer_number AS importer_number,
    filer_code AS filer_code,
    CAST(entry_date AS DATE) AS entry_date,
    CAST(entry_summary_date AS DATE) AS entry_summary_date,
    port_code AS port_code,
    mode_of_transport AS mode_of_transport,
    broker_id AS broker_id,
    country_of_export AS country_of_export,
    UPPER(liquidation_status) AS liquidation_status,
    CAST(liquidation_date AS DATE) AS liquidation_date,
    CAST(scheduled_liquidation_date AS DATE) AS scheduled_liquidation_date,
    CAST(extension_flag AS BIT) AS extension_flag,
    CAST(protest_filed AS BIT) AS protest_filed,
    CAST(protest_date AS DATE) AS protest_date,
    CAST(header_total_entered_value AS NUMERIC(18, 2)) AS header_total_entered_value,
    CAST(header_total_duty AS NUMERIC(18, 2)) AS header_total_duty,
    CAST(mpf_amount AS NUMERIC(18, 2)) AS mpf_amount
  FROM raw.entry_header
) AS temp;
