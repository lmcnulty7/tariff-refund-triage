-- Transpiled from sql/duckdb/10_staging/04_stg_entry_tariff.sql by sqlglot 30.33.0 (read=duckdb, write=tsql).
DROP TABLE IF EXISTS staging.stg_entry_tariff;

/* Staging: one row per HTS number reported on a line (Chapter 99 numbers first, then the base HTS). */
/* IEEPA lines are identified by joining to the researched reference table, not by a label in the data. The same */
/* holds for the 2026 duty stack programs (ref.stack_ch99). */
/* Exemption headings (for example 9903.02.19, EU goods already at 15% or more) count as IEEPA headings: they */
/* must be reported, but carry zero duty. */
SELECT
  *
INTO staging.stg_entry_tariff
FROM (
  SELECT
    t.entry_number AS entry_number,
    CAST(t.line_number AS INTEGER) AS line_number,
    CAST(t.tariff_seq AS INTEGER) AS tariff_seq,
    t.hts_number AS hts_number,
    CASE
      WHEN SUBSTRING(t.hts_number, 1, 2) = '99'
      THEN CAST(1 AS BIT)
      ELSE CAST(0 AS BIT)
    END AS is_chapter99,
    CASE WHEN NOT r.heading_digits IS NULL THEN CAST(1 AS BIT) ELSE CAST(0 AS BIT) END AS is_ieepa,
    r.program AS ieepa_program,
    s.program AS stack_program,
    s.kind AS stack_kind,
    CAST(t.rate_pct AS NUMERIC(9, 4)) AS rate_pct,
    CAST(t.duty_amount AS NUMERIC(18, 2)) AS duty_amount
  FROM raw.entry_tariff AS t
  LEFT JOIN (
    SELECT
      heading_digits AS heading_digits,
      MIN(program) AS program
    FROM ref.ieepa_ch99
    GROUP BY
      heading_digits
  ) AS r
    ON r.heading_digits = t.hts_number
  /* the 2026 duty stack (Section 122, Section 301, Section 232): program and kind of each heading, from the */
  /* reference table built from config/tariff_stack.yaml. A heading has one program and one kind. */
  LEFT JOIN (
    SELECT
      heading_digits AS heading_digits,
      MIN(program) AS program,
      MIN(kind) AS kind
    FROM ref.stack_ch99
    GROUP BY
      heading_digits
  ) AS s
    ON s.heading_digits = t.hts_number
) AS temp;
