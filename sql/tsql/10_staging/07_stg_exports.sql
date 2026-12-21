-- Transpiled from sql/duckdb/10_staging/07_stg_exports.sql by sqlglot 30.33.0 (read=duckdb, write=tsql).
DROP TABLE IF EXISTS staging.stg_exports;

/* Staging: client ERP export shipments (proof of export for drawback). */
SELECT
  *
INTO staging.stg_exports
FROM (
  SELECT
    export_id AS export_id,
    importer_id AS importer_id,
    CAST(export_date AS DATE) AS export_date,
    part_number AS part_number,
    schedule_b AS schedule_b,
    SUBSTRING(schedule_b, 1, 8) AS hts8,
    destination_country AS destination_country,
    CAST(quantity AS BIGINT) AS quantity,
    CAST(unit_value AS NUMERIC(18, 4)) AS unit_value,
    CAST(export_value AS NUMERIC(18, 2)) AS export_value,
    itn AS itn,
    lot_entry_number /* import line the shipment was picked from; */ AS lot_entry_number,
    CAST(lot_line_number AS INTEGER) AS lot_line_number /* NULL when the ERP did not keep it */
  FROM raw.exports
) AS temp;
