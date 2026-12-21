-- Transpiled from sql/duckdb/10_staging/01_stg_importer.sql by sqlglot 30.33.0 (read=duckdb, write=tsql).
DROP TABLE IF EXISTS staging.stg_importer;

/* Staging: importer master (fictional importers of record). */
SELECT
  *
INTO staging.stg_importer
FROM (
  SELECT
    importer_id AS importer_id,
    name AS importer_name,
    importer_number AS importer_number,
    filer_code AS filer_code,
    industry AS industry,
    CAST(cit_action_filed AS BIT) AS cit_action_filed,
    CAST(cit_action_date AS DATE) AS cit_action_date
  FROM raw.importer
) AS temp;
