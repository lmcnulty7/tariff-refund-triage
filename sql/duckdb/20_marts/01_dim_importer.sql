-- Dimension: importer of record.
CREATE OR REPLACE TABLE marts.dim_importer AS
SELECT importer_id, importer_name, importer_number, filer_code, industry, cit_action_filed, cit_action_date
FROM staging.stg_importer;
