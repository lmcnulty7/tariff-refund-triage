-- Staging: client ERP commercial invoice lines.
CREATE OR REPLACE TABLE staging.stg_invoices AS
SELECT
    invoice_number,
    CAST(invoice_line AS INTEGER)               AS invoice_line,
    importer_id,
    supplier_name,
    CAST(invoice_date AS DATE)                  AS invoice_date,
    part_number,
    CAST(quantity AS BIGINT)                    AS quantity,
    CAST(unit_price AS DECIMAL(18, 4))          AS unit_price,
    CAST(invoice_value AS DECIMAL(18, 2))       AS invoice_value,
    currency,
    incoterm
FROM raw.invoices;
