-- Transpiled from sql/duckdb/30_validation/12_s301fl_cap_ignored.sql by sqlglot 30.33.0 (read=duckdb, write=tsql).
/* V13 S301FL_CAP_IGNORED: a product of an economy whose forced-labor Section 301 rate is a cap that includes */
/* the column 1 rate (EU member states and Taiwan 10%, Japan, South Korea and Switzerland 12.5%), where the */
/* column 1 rate plus the Section 301 rate filed exceeds the cap. The excess was not owed. */
INSERT INTO marts.dq_exceptions
SELECT
  'V13_S301FL_CAP_IGNORED',
  l.importer_id,
  t.entry_number,
  t.line_number,
  l.part_number,
  'column 1 rate ' + CAST(h.general_rate_pct AS VARCHAR(MAX)) + ' plus Section 301 rate ' + CAST(t.rate_pct AS VARCHAR(MAX)) + ' exceeds the ' + CAST(c.cap_pct AS VARCHAR(MAX)) + ' percent cap for ' + l.country_of_origin,
  ROUND(
    CAST(l.entered_value * (
      CASE
        WHEN h.general_rate_pct >= c.cap_pct
        THEN t.rate_pct
        ELSE h.general_rate_pct + t.rate_pct - c.cap_pct
      END
    ) AS FLOAT) / 100,
    2
  )
FROM marts.fct_entry_tariff AS t
JOIN marts.fct_entry_line AS l
  ON l.entry_number = t.entry_number AND l.line_number = t.line_number
JOIN ref.stack_fl_country AS c
  ON c.country_code = l.country_of_origin AND c.tier = 'CAP'
JOIN ref.hts AS h
  ON h.hts10 = l.hts10
WHERE
  t.duty_program = 'SECTION_301_FL'
  AND t.rate_pct > 0
  AND h.general_rate_pct + t.rate_pct > c.cap_pct + 0.0001;
