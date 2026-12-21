-- Staging: one row per entry summary line. Blank MIDs are normalized to NULL.
CREATE OR REPLACE TABLE staging.stg_entry_line AS
SELECT
    entry_number,
    CAST(line_number AS INTEGER)                AS line_number,
    part_number,
    hts10,
    SUBSTRING(hts10, 1, 8)                      AS hts8,
    SUBSTRING(hts10, 1, 2)                      AS hts_chapter,
    UPPER(country_of_origin)                    AS country_of_origin,
    NULLIF(TRIM(mid), '')                       AS mid,
    CAST(entered_value AS DECIMAL(18, 2))       AS entered_value,
    NULLIF(TRIM(spi_code), '')                  AS spi_code,
    CAST(quantity AS BIGINT)                    AS quantity,
    unit,
    invoice_number,
    CAST(invoice_line AS INTEGER)               AS invoice_line
FROM raw.entry_line;
