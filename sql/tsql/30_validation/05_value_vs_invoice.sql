-- Transpiled from sql/duckdb/30_validation/05_value_vs_invoice.sql by sqlglot 30.33.0 (read=duckdb, write=tsql).
/* V05 VALUE_MISMATCH: entered value differs from the commercial invoice by more than 2 percent. */
/* (Entered value is reported in whole dollars, so a small tolerance absorbs rounding.) */
INSERT INTO marts.dq_exceptions
SELECT
  'V05_VALUE_MISMATCH',
  l.importer_id,
  l.entry_number,
  l.line_number,
  l.part_number,
  'entered ' + CAST(l.entered_value AS VARCHAR(MAX)) + ' vs invoice ' + CAST(i.invoice_value AS VARCHAR(MAX)),
  CAST(CAST((
    i.invoice_value - l.entered_value
  ) * l.total_duty AS FLOAT) / NULLIF(l.entered_value, 0) AS NUMERIC(18, 2))
FROM marts.fct_entry_line AS l
JOIN staging.stg_invoices AS i
  ON i.invoice_number = l.invoice_number AND i.invoice_line = l.invoice_line
WHERE
  ABS(l.entered_value - i.invoice_value) > 0.02 * i.invoice_value;
