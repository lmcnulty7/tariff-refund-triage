-- Staging: client ERP part master (expected classification and origin).
CREATE OR REPLACE TABLE staging.stg_part_master AS
SELECT
    importer_id,
    part_number,
    description,
    product_family,
    expected_hts10,
    UPPER(origin_country)                       AS origin_country,
    CAST(usmca_eligible AS BOOLEAN)             AS usmca_eligible,
    supplier_name,
    supplier_mid,
    CAST(unit_price AS DECIMAL(18, 4))          AS unit_price,
    unit
FROM raw.part_master;
