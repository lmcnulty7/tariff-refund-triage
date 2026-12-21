-- Transpiled from sql/duckdb/30_validation/10_s232_s301fl_stacked.sql by sqlglot 30.33.0 (read=duckdb, write=tsql).
/* V11 S232_S301FL_STACKED: a line that pays a Section 232 duty and also the forced-labor Section 301 duty. */
/* Goods provided for in the listed Section 232 headings are exempt from that Section 301 duty and should carry */
/* the exemption heading 9903.05.90 instead (U.S. note 52(f); config/tariff_stack.yaml). The Section 301 */
/* amount was not owed. */
INSERT INTO marts.dq_exceptions
SELECT
  'V11_S232_S301FL_STACKED',
  l.importer_id,
  l.entry_number,
  l.line_number,
  l.part_number,
  'Section 232 duty ' + CAST(l.s232_duty AS VARCHAR(MAX)) + ' and forced-labor Section 301 duty ' + CAST(l.s301fl_duty AS VARCHAR(MAX)) + ' on the same line; expected exemption heading 9903.05.90',
  l.s301fl_duty
FROM marts.fct_entry_line AS l
WHERE
  l.s232_duty > 0 AND l.s301fl_duty > 0;
