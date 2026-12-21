-- Fact: one row per reported HTS number per line, with the duty program attached.
CREATE OR REPLACE TABLE marts.fct_entry_tariff AS
SELECT
    t.entry_number,
    t.line_number,
    t.tariff_seq,
    t.hts_number,
    t.is_chapter99,
    t.is_ieepa,
    -- program by reference table, not by number prefix. China Section 301 keeps its round 1 label.
    CASE WHEN t.is_ieepa THEN 'IEEPA'
         WHEN t.stack_program = 'SECTION_301_CN' THEN 'SECTION_301'
         WHEN t.stack_program IS NOT NULL THEN t.stack_program
         WHEN t.is_chapter99 THEN 'OTHER_CH99'
         ELSE 'BASE' END                         AS duty_program,
    t.stack_kind                                 AS filing_kind,
    t.ieepa_program,
    t.rate_pct,
    t.duty_amount
FROM staging.stg_entry_tariff AS t;
