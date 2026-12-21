-- Transpiled from sql/duckdb/20_marts/06_fct_entry_tariff.sql by sqlglot 30.33.0 (read=duckdb, write=tsql).
DROP TABLE IF EXISTS marts.fct_entry_tariff;

/* Fact: one row per reported HTS number per line, with the duty program attached. */
SELECT
  *
INTO marts.fct_entry_tariff
FROM (
  SELECT
    t.entry_number AS entry_number,
    t.line_number AS line_number,
    t.tariff_seq AS tariff_seq,
    t.hts_number AS hts_number,
    t.is_chapter99 AS is_chapter99,
    t.is_ieepa AS is_ieepa,
    CASE
      WHEN t.is_ieepa <> 0
      THEN 'IEEPA'
      WHEN t.stack_program = 'SECTION_301_CN'
      THEN 'SECTION_301'
      WHEN NOT t.stack_program IS NULL
      THEN t.stack_program
      WHEN t.is_chapter99 <> 0
      THEN 'OTHER_CH99'
      ELSE 'BASE'
    END AS duty_program, /* program by reference table, not by number prefix. China Section 301 keeps its round 1 label. */
    t.stack_kind AS filing_kind,
    t.ieepa_program AS ieepa_program,
    t.rate_pct AS rate_pct,
    t.duty_amount AS duty_amount
  FROM staging.stg_entry_tariff AS t
) AS temp;
