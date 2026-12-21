-- Transpiled from sql/duckdb/30_validation/07_ch99_out_of_window.sql by sqlglot 30.33.0 (read=duckdb, write=tsql).
/* V07 CH99_OUT_OF_WINDOW: an IEEPA Chapter 99 number reported on a line entered outside that heading's */
/* effective window in the researched reference table (end_date there is exclusive). The duty was not owed. */
INSERT INTO marts.dq_exceptions
SELECT
  'V07_CH99_OUT_OF_WINDOW',
  l.importer_id,
  t.entry_number,
  t.line_number,
  l.part_number,
  t.hts_number + ' reported on ' + CAST(l.entry_date AS VARCHAR(MAX)) + ', window ' + CAST(r.effective_date AS VARCHAR(MAX)) + ' to ' + CAST(r.end_date AS VARCHAR(MAX)),
  t.duty_amount
FROM marts.fct_entry_tariff AS t
JOIN marts.fct_entry_line AS l
  ON l.entry_number = t.entry_number AND l.line_number = t.line_number
JOIN (
  SELECT
    heading_digits AS heading_digits,
    MIN(effective_date) AS effective_date,
    MAX(end_date_inclusive) AS end_date
  FROM ref.ieepa_ch99
  GROUP BY
    heading_digits
) AS r
  ON r.heading_digits = t.hts_number
WHERE
  t.is_ieepa <> 0
  AND (
    l.entry_date < r.effective_date OR l.entry_date > r.end_date
  );
