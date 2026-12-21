-- Analytics: IEEPA duty by importer, IEEPA program and entry month (feeds the trend chart).
CREATE OR REPLACE TABLE marts.ieepa_by_program_month AS
SELECT
    l.importer_id,
    t.ieepa_program,
    STRFTIME(l.entry_date, '%Y-%m')  AS entry_month,
    COUNT(*)                         AS tariff_lines,
    SUM(t.duty_amount)               AS ieepa_duty
FROM marts.fct_entry_tariff AS t
JOIN marts.fct_entry_line AS l ON l.entry_number = t.entry_number AND l.line_number = t.line_number
WHERE t.is_ieepa
GROUP BY l.importer_id, t.ieepa_program, STRFTIME(l.entry_date, '%Y-%m');
