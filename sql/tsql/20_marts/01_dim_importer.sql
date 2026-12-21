-- Transpiled from sql/duckdb/20_marts/01_dim_importer.sql by sqlglot 30.33.0 (read=duckdb, write=tsql).
DROP TABLE IF EXISTS marts.dim_importer;

/* Dimension: importer of record. */
SELECT
  *
INTO marts.dim_importer
FROM (
  SELECT
    importer_id AS importer_id,
    importer_name AS importer_name,
    importer_number AS importer_number,
    filer_code AS filer_code,
    industry AS industry,
    cit_action_filed AS cit_action_filed,
    cit_action_date AS cit_action_date
  FROM staging.stg_importer
) AS temp;
