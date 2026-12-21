-- Transpiled from sql/duckdb/30_validation/13_s301fl_missing.sql by sqlglot 30.33.0 (read=duckdb, write=tsql).
/* V14 S301FL_MISSING: a product of one of the 60 economies, entered on or after the forced-labor Section 301 */
/* start date, with no heading of that program on the line at all. A covered line always carries one: a duty */
/* heading, the zero-duty cap heading, or an exemption heading (annex product, Section 232 goods, USMCA). */
/* Duty at stake is what the rule would charge: the flat rate, or the cap less the column 1 rate. */
INSERT INTO marts.dq_exceptions
SELECT
  'V14_S301FL_MISSING',
  l.importer_id,
  l.entry_number,
  l.line_number,
  l.part_number,
  'product of ' + l.country_of_origin + ' entered ' + CAST(l.entry_date AS VARCHAR(MAX)) + ' with no forced-labor Section 301 heading; expected ' + c.heading,
  ROUND(
    CAST(l.entered_value * (
      CASE
        WHEN c.tier = 'FLAT'
        THEN c.rate_pct
        WHEN h.general_rate_pct >= c.cap_pct
        THEN 0
        ELSE c.cap_pct - h.general_rate_pct
      END
    ) AS FLOAT) / 100,
    2
  )
FROM marts.fct_entry_line AS l
JOIN ref.stack_fl_country AS c
  ON c.country_code = l.country_of_origin
JOIN ref.hts AS h
  ON h.hts10 = l.hts10
CROSS JOIN ref.params AS p
LEFT JOIN (
  SELECT
    entry_number AS entry_number,
    line_number AS line_number,
    COUNT_BIG(*) AS rows_filed
  FROM marts.fct_entry_tariff
  WHERE
    duty_program = 'SECTION_301_FL'
  GROUP BY
    entry_number,
    line_number
) AS f
  ON f.entry_number = l.entry_number AND f.line_number = l.line_number
WHERE
  l.entry_date >= p.s301fl_start AND f.rows_filed IS NULL;
