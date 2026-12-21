-- Staging: importer master (fictional importers of record).
CREATE OR REPLACE TABLE staging.stg_importer AS
SELECT
    importer_id,
    name                                   AS importer_name,
    importer_number,
    filer_code,
    industry,
    CAST(cit_action_filed AS BOOLEAN)      AS cit_action_filed,
    CAST(cit_action_date AS DATE)          AS cit_action_date
FROM raw.importer;
