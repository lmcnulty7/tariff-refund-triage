-- Transpiled from sql/duckdb/10_staging/06_stg_invoices.sql by sqlglot 30.33.0 (read=duckdb, write=tsql).
DROP TABLE IF EXISTS staging.stg_invoices;

/* Staging: client ERP commercial invoice lines. */
SELECT
  *
INTO staging.stg_invoices
FROM (
  SELECT
    invoice_number AS invoice_number,
    CAST(invoice_line AS INTEGER) AS invoice_line,
    importer_id AS importer_id,
    supplier_name AS supplier_name,
    CAST(invoice_date AS DATE) AS invoice_date,
    part_number AS part_number,
    CAST(quantity AS BIGINT) AS quantity,
    CAST(unit_price AS NUMERIC(18, 4)) AS unit_price,
    CAST(invoice_value AS NUMERIC(18, 2)) AS invoice_value,
    currency AS currency,
    incoterm AS incoterm
  FROM raw.invoices
) AS temp;
