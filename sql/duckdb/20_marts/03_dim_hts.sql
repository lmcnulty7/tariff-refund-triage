-- Dimension: HTS numbers seen in the data. Base 10-digit lines come from the USITC pull; Chapter 99 numbers
-- come from the IEEPA reference table or the duty stack reference table (Section 122, Section 301, Section 232).
CREATE OR REPLACE TABLE marts.dim_hts AS
WITH used AS (
    SELECT DISTINCT hts_number FROM staging.stg_entry_tariff
)
SELECT
    u.hts_number,
    CASE WHEN SUBSTRING(u.hts_number, 1, 2) = '99' THEN TRUE ELSE FALSE END AS is_chapter99,
    SUBSTRING(u.hts_number, 1, 2)               AS chapter,
    SUBSTRING(u.hts_number, 1, 4)               AS heading,
    COALESCE(h.description, i.description, s.program || ' (' || s.kind || ')', 'Chapter 99 additional duty') AS description,
    h.general_rate_pct,
    h.usmca_free,
    COALESCE(i.program, CASE WHEN s.program = 'SECTION_301_CN' THEN 'SECTION_301'
                             WHEN s.program IS NOT NULL THEN s.program
                             WHEN SUBSTRING(u.hts_number, 1, 2) = '99' THEN 'OTHER_CH99'
                             ELSE 'BASE' END) AS duty_program
FROM used AS u
LEFT JOIN ref.hts AS h ON h.hts10 = u.hts_number
LEFT JOIN (
    SELECT heading_digits, MIN(program) AS program, MIN(description) AS description
    FROM ref.ieepa_ch99 GROUP BY heading_digits
) AS i ON i.heading_digits = u.hts_number
LEFT JOIN (
    SELECT heading_digits, MIN(program) AS program, MIN(kind) AS kind
    FROM ref.stack_ch99 GROUP BY heading_digits
) AS s ON s.heading_digits = u.hts_number;
