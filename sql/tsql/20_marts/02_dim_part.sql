-- Transpiled from sql/duckdb/20_marts/02_dim_part.sql by sqlglot 30.33.0 (read=duckdb, write=tsql).
DROP TABLE IF EXISTS marts.dim_part;

/* Dimension: part (client ERP): description, approved classification, origin and USMCA support. */
SELECT
  *
INTO marts.dim_part
FROM (
  SELECT
    p.importer_id AS importer_id,
    p.part_number AS part_number,
    p.description AS description,
    p.product_family AS product_family,
    p.expected_hts10 AS expected_hts10,
    p.origin_country AS origin_country,
    p.usmca_eligible AS usmca_eligible,
    p.supplier_name AS supplier_name,
    p.supplier_mid AS supplier_mid,
    p.unit_price AS unit_price,
    p.unit AS unit
  FROM staging.stg_part_master AS p
) AS temp;
