-- Staging: one row per entry summary (CBP Form 7501 header).
CREATE OR REPLACE TABLE staging.stg_entry_header AS
SELECT
    entry_number,
    entry_type,
    importer_id,
    importer_number,
    filer_code,
    CAST(entry_date AS DATE)                    AS entry_date,
    CAST(entry_summary_date AS DATE)            AS entry_summary_date,
    port_code,
    mode_of_transport,
    broker_id,
    country_of_export,
    UPPER(liquidation_status)                   AS liquidation_status,
    CAST(liquidation_date AS DATE)              AS liquidation_date,
    CAST(scheduled_liquidation_date AS DATE)    AS scheduled_liquidation_date,
    CAST(extension_flag AS BOOLEAN)             AS extension_flag,
    CAST(protest_filed AS BOOLEAN)              AS protest_filed,
    CAST(protest_date AS DATE)                  AS protest_date,
    CAST(header_total_entered_value AS DECIMAL(18, 2)) AS header_total_entered_value,
    CAST(header_total_duty AS DECIMAL(18, 2))   AS header_total_duty,
    CAST(mpf_amount AS DECIMAL(18, 2))          AS mpf_amount
FROM raw.entry_header;
