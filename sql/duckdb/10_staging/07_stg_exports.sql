-- Staging: client ERP export shipments (proof of export for drawback).
CREATE OR REPLACE TABLE staging.stg_exports AS
SELECT
    export_id,
    importer_id,
    CAST(export_date AS DATE)                   AS export_date,
    part_number,
    schedule_b,
    SUBSTRING(schedule_b, 1, 8)                 AS hts8,
    destination_country,
    CAST(quantity AS BIGINT)                    AS quantity,
    CAST(unit_value AS DECIMAL(18, 4))          AS unit_value,
    CAST(export_value AS DECIMAL(18, 2))        AS export_value,
    itn,
    lot_entry_number,                                            -- import line the shipment was picked from;
    CAST(lot_line_number AS INTEGER)            AS lot_line_number   -- NULL when the ERP did not keep it
FROM raw.exports;
