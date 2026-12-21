-- Hand-tuned T-SQL for sql/duckdb/30_validation/06_ch99_missing.sql (runs on Azure SQL in place of sql/tsql/).
-- Why: T-SQL STRING_AGG has no DISTINCT, and sqlglot drops the keyword (it warns), which would list a heading
-- twice when two schedule rows share it. Fix: de-duplicate (line, heading) pairs first, then aggregate.
-- WITHIN GROUP (ORDER BY heading) makes the text deterministic; the row count is unchanged.
/* V06 CH99_MISSING: the schedule says an IEEPA Chapter 99 line applies (origin and entry date inside a */
/* program window, no USMCA claim where the program exempts USMCA goods) but none was reported. */
WITH matched AS (
  SELECT
    l.entry_number,
    l.line_number,
    s.heading,
    MAX(s.rate_pct) AS rate_pct
  FROM marts.fct_entry_line AS l
  JOIN ref.ieepa_synth_schedule AS s
    ON (
      s.country = l.country_of_origin
      OR (
        s.country = 'ALL'
        AND CHARINDEX(l.country_of_origin, COALESCE(s.excluded_countries, '')) = 0
      )
    )
    AND l.entry_date BETWEEN s.effective_date AND s.end_date
    AND NOT (
      COALESCE(l.spi_code, '') = 'S'
      AND NOT s.usmca_exempt_from IS NULL
      AND l.entry_date >= s.usmca_exempt_from
    )
  GROUP BY
    l.entry_number,
    l.line_number,
    s.heading
), expected AS (
  SELECT
    entry_number,
    line_number,
    MAX(rate_pct) AS expected_rate_pct,
    STRING_AGG(heading, ';') WITHIN GROUP (ORDER BY heading) AS expected_headings
  FROM matched
  GROUP BY
    entry_number,
    line_number
)
INSERT INTO marts.dq_exceptions
SELECT
  'V06_CH99_MISSING',
  l.importer_id,
  l.entry_number,
  l.line_number,
  l.part_number,
  'expected ' + e.expected_headings + ' on ' + CAST(l.entry_date AS VARCHAR(MAX)),
  0
FROM marts.fct_entry_line AS l
JOIN expected AS e
  ON e.entry_number = l.entry_number AND e.line_number = l.line_number
WHERE
  l.ieepa_line_count = 0;
