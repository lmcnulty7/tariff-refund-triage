-- Transpiled from sql/duckdb/30_validation/04_duplicate_lines.sql by sqlglot 30.33.0 (read=duckdb, write=tsql).
/* V04 DUPLICATE_LINE: the same invoice line keyed twice within one entry (same invoice line, part, HTS, */
/* origin, quantity and value). Matching on the invoice line separates true re-keys from two genuine shipments */
/* of the same part. The first occurrence is kept; later copies are exceptions. */
WITH ranked AS (
  SELECT
    l.*,
    ROW_NUMBER() OVER (
      PARTITION BY entry_number, invoice_number, invoice_line, part_number, hts10, country_of_origin, quantity, entered_value
      ORDER BY CASE WHEN line_number IS NULL THEN 1 ELSE 0 END, line_number
    ) AS rn
  FROM marts.fct_entry_line AS l
)
INSERT INTO marts.dq_exceptions
SELECT
  'V04_DUPLICATE_LINE',
  importer_id,
  entry_number,
  line_number,
  part_number,
  'duplicate of an earlier line in the entry',
  total_duty
FROM ranked
WHERE
  rn > 1;
