-- Transpiled from sql/duckdb/30_validation/00_exceptions_table.sql by sqlglot 30.33.0 (read=duckdb, write=tsql).
DROP TABLE IF EXISTS marts.dq_exceptions;

/* Validation: one table collects every exception row; each check file inserts its findings. */
CREATE TABLE marts.dq_exceptions (
  check_id VARCHAR(MAX),
  importer_id VARCHAR(MAX),
  entry_number VARCHAR(MAX),
  line_number INTEGER,
  part_number VARCHAR(MAX),
  detail VARCHAR(MAX),
  duty_at_stake NUMERIC(18, 2)
);
