-- Transpiled from sql/duckdb/30_validation/03_origin_mismatch.sql by sqlglot 30.33.0 (read=duckdb, write=tsql).
/* V03 ORIGIN_MISMATCH: declared country of origin differs from the ERP part master origin. */
INSERT INTO marts.dq_exceptions
SELECT
  'V03_ORIGIN_MISMATCH',
  l.importer_id,
  l.entry_number,
  l.line_number,
  l.part_number,
  'declared ' + l.country_of_origin + ', part master ' + p.origin_country,
  l.total_duty
FROM marts.fct_entry_line AS l
JOIN marts.dim_part AS p
  ON p.importer_id = l.importer_id AND p.part_number = l.part_number
WHERE
  l.country_of_origin <> p.origin_country;
