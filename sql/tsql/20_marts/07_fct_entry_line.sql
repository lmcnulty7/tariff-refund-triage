-- Transpiled from sql/duckdb/20_marts/07_fct_entry_line.sql by sqlglot 30.33.0 (read=duckdb, write=tsql).
DROP TABLE IF EXISTS marts.fct_entry_line;

/* Fact: one row per entry line with header context and duty split by program. s301_duty is the China */
/* Section 301 duty (round 1 name); the 2026 programs have their own columns. */
WITH duty AS (
  SELECT
    entry_number AS entry_number,
    line_number AS line_number,
    SUM(CASE WHEN duty_program = 'BASE' THEN duty_amount ELSE 0 END) AS base_duty,
    SUM(CASE WHEN duty_program = 'SECTION_301' THEN duty_amount ELSE 0 END) AS s301_duty,
    SUM(CASE WHEN duty_program = 'IEEPA' THEN duty_amount ELSE 0 END) AS ieepa_duty,
    SUM(CASE WHEN duty_program = 'SECTION_122' THEN duty_amount ELSE 0 END) AS s122_duty,
    SUM(CASE WHEN duty_program = 'SECTION_301_BR' THEN duty_amount ELSE 0 END) AS s301br_duty,
    SUM(CASE WHEN duty_program = 'SECTION_301_FL' THEN duty_amount ELSE 0 END) AS s301fl_duty,
    SUM(
      CASE
        WHEN duty_program IN ('SECTION_232_AUTO_PARTS', 'SECTION_232_METALS')
        THEN duty_amount
        ELSE 0
      END
    ) AS s232_duty,
    SUM(CASE WHEN duty_program = 'OTHER_CH99' THEN duty_amount ELSE 0 END) AS other_ch99_duty,
    SUM(duty_amount) AS total_duty,
    COUNT_BIG(CASE WHEN duty_program = 'IEEPA' THEN 1 END) AS ieepa_line_count
  FROM marts.fct_entry_tariff
  GROUP BY
    entry_number,
    line_number
)
SELECT
  *
INTO marts.fct_entry_line
FROM (
  SELECT
    l.entry_number AS entry_number,
    l.line_number AS line_number,
    h.importer_id AS importer_id,
    h.entry_type AS entry_type,
    h.entry_date AS entry_date,
    h.port_code AS port_code,
    l.part_number AS part_number,
    l.hts10 AS hts10,
    l.hts8 AS hts8,
    l.hts_chapter AS hts_chapter,
    l.country_of_origin AS country_of_origin,
    l.mid AS mid,
    l.spi_code AS spi_code,
    l.quantity AS quantity,
    l.unit AS unit,
    l.entered_value AS entered_value,
    l.invoice_number AS invoice_number,
    l.invoice_line AS invoice_line,
    COALESCE(d.base_duty, 0) AS base_duty,
    COALESCE(d.s301_duty, 0) AS s301_duty,
    COALESCE(d.ieepa_duty, 0) AS ieepa_duty,
    COALESCE(d.s122_duty, 0) AS s122_duty,
    COALESCE(d.s301br_duty, 0) AS s301br_duty,
    COALESCE(d.s301fl_duty, 0) AS s301fl_duty,
    COALESCE(d.s232_duty, 0) AS s232_duty,
    COALESCE(d.other_ch99_duty, 0) AS other_ch99_duty,
    COALESCE(d.total_duty, 0) AS total_duty,
    COALESCE(d.ieepa_line_count, 0) AS ieepa_line_count
  FROM staging.stg_entry_line AS l
  JOIN staging.stg_entry_header AS h
    ON h.entry_number = l.entry_number
  LEFT JOIN duty AS d
    ON d.entry_number = l.entry_number AND d.line_number = l.line_number
) AS temp;
