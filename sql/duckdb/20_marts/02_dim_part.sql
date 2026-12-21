-- Dimension: part (client ERP): description, approved classification, origin and USMCA support.
CREATE OR REPLACE TABLE marts.dim_part AS
SELECT
    p.importer_id,
    p.part_number,
    p.description,
    p.product_family,
    p.expected_hts10,
    p.origin_country,
    p.usmca_eligible,
    p.supplier_name,
    p.supplier_mid,
    p.unit_price,
    p.unit
FROM staging.stg_part_master AS p;
