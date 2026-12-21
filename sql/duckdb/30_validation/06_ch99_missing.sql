-- V06 CH99_MISSING: the schedule says an IEEPA Chapter 99 line applies (origin and entry date inside a
-- program window, no USMCA claim where the program exempts USMCA goods) but none was reported.
INSERT INTO marts.dq_exceptions
WITH expected AS (
    SELECT
        l.entry_number,
        l.line_number,
        MAX(s.rate_pct) AS expected_rate_pct,
        STRING_AGG(DISTINCT s.heading, ';') AS expected_headings
    FROM marts.fct_entry_line AS l
    JOIN ref.ieepa_synth_schedule AS s
      ON (s.country = l.country_of_origin
          OR (s.country = 'ALL' AND POSITION(l.country_of_origin IN COALESCE(s.excluded_countries, '')) = 0))
     AND l.entry_date BETWEEN s.effective_date AND s.end_date
     AND NOT (COALESCE(l.spi_code, '') = 'S' AND s.usmca_exempt_from IS NOT NULL AND l.entry_date >= s.usmca_exempt_from)
    GROUP BY l.entry_number, l.line_number
)
SELECT
    'V06_CH99_MISSING',
    l.importer_id,
    l.entry_number,
    l.line_number,
    l.part_number,
    'expected ' || e.expected_headings || ' on ' || CAST(l.entry_date AS VARCHAR),
    0
FROM marts.fct_entry_line AS l
JOIN expected AS e ON e.entry_number = l.entry_number AND e.line_number = l.line_number
WHERE l.ieepa_line_count = 0;
