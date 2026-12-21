-- Dimension: HTS numbers seen in the data. Base 10-digit lines come from the USITC pull; Chapter 99 numbers
-- come from the IEEPA reference table or are labeled as other Chapter 99 programs (for example Section 301).
CREATE OR REPLACE TABLE marts.dim_hts AS
WITH used AS (
    SELECT DISTINCT hts_number FROM staging.stg_entry_tariff
)
SELECT
    u.hts_number,
    CASE WHEN SUBSTRING(u.hts_number, 1, 2) = '99' THEN TRUE ELSE FALSE END AS is_chapter99,
    SUBSTRING(u.hts_number, 1, 2)               AS chapter,
    SUBSTRING(u.hts_number, 1, 4)               AS heading,
    COALESCE(h.description, i.description, 'Chapter 99 additional duty') AS description,
    h.general_rate_pct,
    h.usmca_free,
    COALESCE(i.program, CASE WHEN SUBSTRING(u.hts_number, 1, 6) = '990388' THEN 'SECTION_301'
                             WHEN SUBSTRING(u.hts_number, 1, 2) = '99' THEN 'OTHER_CH99'
                             ELSE 'BASE' END) AS duty_program
FROM used AS u
LEFT JOIN ref.hts AS h ON h.hts10 = u.hts_number
LEFT JOIN (
    SELECT heading_digits, MIN(program) AS program, MIN(description) AS description
    FROM ref.ieepa_ch99 GROUP BY heading_digits
) AS i ON i.heading_digits = u.hts_number;
