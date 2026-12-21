-- Transpiled from sql/duckdb/30_validation/11_s122_out_of_window.sql by sqlglot 30.33.0 (read=duckdb, write=tsql).
/* V12 S122_OUT_OF_WINDOW: the Section 122 surcharge (9903.03.01) on a line entered outside its window, */
/* 2026-02-24 through 2026-07-23 (ref.params, from config/tariff_stack.yaml). The duty was not owed. */
INSERT INTO marts.dq_exceptions
SELECT
  'V12_S122_OUT_OF_WINDOW',
  l.importer_id,
  t.entry_number,
  t.line_number,
  l.part_number,
  t.hts_number + ' reported on ' + CAST(l.entry_date AS VARCHAR(MAX)) + ', window ' + CAST(p.s122_start AS VARCHAR(MAX)) + ' to ' + CAST(p.s122_end AS VARCHAR(MAX)),
  t.duty_amount
FROM marts.fct_entry_tariff AS t
JOIN marts.fct_entry_line AS l
  ON l.entry_number = t.entry_number AND l.line_number = t.line_number
CROSS JOIN ref.params AS p
WHERE
  t.duty_program = 'SECTION_122'
  AND t.filing_kind = 'DUTY'
  AND (
    l.entry_date < p.s122_start OR l.entry_date > p.s122_end
  );
