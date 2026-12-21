-- Dimension: customs brokers (fictional). Each importer uses one broker for land-border entries and one for
-- ocean entries; fct_entry.broker_id says which broker filed an entry.
CREATE OR REPLACE TABLE marts.dim_broker AS
SELECT
    broker_id,
    broker_name,
    importer_id,
    mode_of_transport
FROM raw.broker;
