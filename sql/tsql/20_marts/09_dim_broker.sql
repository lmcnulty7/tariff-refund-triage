-- Transpiled from sql/duckdb/20_marts/09_dim_broker.sql by sqlglot 30.33.0 (read=duckdb, write=tsql).
DROP TABLE IF EXISTS marts.dim_broker;

/* Dimension: customs brokers (fictional). Each importer uses one broker for land-border entries and one for */
/* ocean entries; fct_entry.broker_id says which broker filed an entry. */
SELECT
  *
INTO marts.dim_broker
FROM (
  SELECT
    broker_id AS broker_id,
    broker_name AS broker_name,
    importer_id AS importer_id,
    mode_of_transport AS mode_of_transport
  FROM raw.broker
) AS temp;
