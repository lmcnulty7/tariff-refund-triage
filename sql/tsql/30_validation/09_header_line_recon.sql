-- Transpiled from sql/duckdb/30_validation/09_header_line_recon.sql by sqlglot 30.33.0 (read=duckdb, write=tsql).
/* V09 HEADER_LINE_RECON: header totals do not equal the sum of the lines (informational; often a */
/* symptom of duplicate or dropped lines). */
INSERT INTO marts.dq_exceptions
SELECT
  'V09_HEADER_LINE_RECON',
  importer_id,
  entry_number,
  NULL,
  NULL,
  'header duty ' + CAST(header_total_duty AS VARCHAR(MAX)) + ' vs lines ' + CAST(line_total_duty AS VARCHAR(MAX)),
  line_total_duty - header_total_duty
FROM marts.fct_entry
WHERE
  header_line_mismatch <> 0;
