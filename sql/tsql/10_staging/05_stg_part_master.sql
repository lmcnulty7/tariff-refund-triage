-- Transpiled from sql/duckdb/10_staging/05_stg_part_master.sql by sqlglot 30.33.0 (read=duckdb, write=tsql).
DROP TABLE IF EXISTS staging.stg_part_master;

/* Staging: client ERP part master (expected classification and origin). */
SELECT
  *
INTO staging.stg_part_master
FROM (
  SELECT
    importer_id AS importer_id,
    part_number AS part_number,
    description AS description,
    product_family AS product_family,
    expected_hts10 AS expected_hts10,
    UPPER(origin_country) AS origin_country,
    CAST(usmca_eligible AS BIT) AS usmca_eligible,
    supplier_name AS supplier_name,
    supplier_mid AS supplier_mid,
    CAST(unit_price AS NUMERIC(18, 4)) AS unit_price,
    unit AS unit
  FROM raw.part_master
) AS temp;
