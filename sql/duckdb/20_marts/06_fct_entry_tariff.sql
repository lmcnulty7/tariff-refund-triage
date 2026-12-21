-- Fact: one row per reported HTS number per line, with the duty program attached.
CREATE OR REPLACE TABLE marts.fct_entry_tariff AS
SELECT
    t.entry_number,
    t.line_number,
    t.tariff_seq,
    t.hts_number,
    t.is_chapter99,
    t.is_ieepa,
    CASE WHEN t.is_ieepa THEN 'IEEPA'
         WHEN SUBSTRING(t.hts_number, 1, 6) = '990388' THEN 'SECTION_301'
         WHEN t.is_chapter99 THEN 'OTHER_CH99'
         ELSE 'BASE' END                         AS duty_program,
    t.ieepa_program,
    t.rate_pct,
    t.duty_amount
FROM staging.stg_entry_tariff AS t;
