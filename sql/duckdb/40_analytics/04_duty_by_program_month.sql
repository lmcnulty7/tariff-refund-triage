-- Analytics: duty by importer, duty program and entry month. Shows the three regimes of 2026 in one table:
-- IEEPA ends in February, the Section 122 surcharge runs from late February to late July, and the two
-- Section 301 actions start in late July, with Section 232 running underneath.
CREATE OR REPLACE TABLE marts.duty_by_program_month AS
SELECT
    l.importer_id,
    t.duty_program,
    STRFTIME(l.entry_date, '%Y-%m')  AS entry_month,
    COUNT(*)                         AS tariff_rows,
    SUM(t.duty_amount)               AS duty
FROM marts.fct_entry_tariff AS t
JOIN marts.fct_entry_line AS l ON l.entry_number = t.entry_number AND l.line_number = t.line_number
GROUP BY l.importer_id, t.duty_program, STRFTIME(l.entry_date, '%Y-%m');
